"""Synchronous HTTP client implementation"""

import httpx
import threading
from typing import Optional, Dict, Any
from .response import make_http_error, validate_success_payload
from .retry import RetryHandler
from .exceptions import (
    OctenTimeoutError,
    OctenConnectionError,
)
from ..utils.constants import (
    DEFAULT_TIMEOUT,
    DEFAULT_MAX_RETRIES,
    DEFAULT_MAX_CONNECTIONS,
    DEFAULT_MAX_KEEPALIVE_CONNECTIONS,
    DEFAULT_KEEPALIVE_EXPIRY,
    HEADER_API_KEY,
    HEADER_AUTHORIZATION,
    HEADER_CONTENT_TYPE,
    HEADER_USER_AGENT,
    USER_AGENT_TEMPLATE,
)


class HTTPClient:
    """Synchronous HTTP client

    Supports connection pooling, keep-alive, HTTP/2, and automatic retry。
    Uses thread-local storage to ensure thread safety.

    Attributes:
        base_url: API base URL
        api_key: API key
        timeout: Default timeout (seconds)
        max_retries: Maximum number of retries
        http2: Whether to enable HTTP/2
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http2: bool = True,
        max_connections: int = DEFAULT_MAX_CONNECTIONS,
        max_keepalive_connections: int = DEFAULT_MAX_KEEPALIVE_CONNECTIONS,
        keepalive_expiry: float = DEFAULT_KEEPALIVE_EXPIRY,
        retry_after_send: bool = True,
    ):
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.http2 = http2
        self.max_connections = max_connections
        self.max_keepalive_connections = max_keepalive_connections
        self.keepalive_expiry = keepalive_expiry

        try:
            from ..version import __version__
            self.user_agent = USER_AGENT_TEMPLATE.format(version=__version__)
        except ImportError:
            self.user_agent = USER_AGENT_TEMPLATE.format(version="unknown")

        self._local = threading.local()

        self._clients_lock = threading.Lock()
        self._all_clients = []

        self._retry_handler = RetryHandler(
            max_retries=max_retries, retry_after_send=retry_after_send
        )

    def _get_client(self) -> httpx.Client:
        """Get httpx.Client instance for current thread

        If current thread does not have a client, create a new one.
        This ensures each thread uses an independent client instance to avoid thread safety issues.

        Returns:
            httpx.Client instance for current thread
        """
        if not hasattr(self._local, "client") or self._local.client is None:
            # ConfigurationConnection pool
            limits = httpx.Limits(
                max_connections=self.max_connections,
                max_keepalive_connections=self.max_keepalive_connections,
                keepalive_expiry=self.keepalive_expiry,
            )

            headers = {
                HEADER_API_KEY: self.api_key,
                HEADER_AUTHORIZATION: f"Bearer {self.api_key}",
                HEADER_CONTENT_TYPE: "application/json",
                HEADER_USER_AGENT: self.user_agent,
            }

            self._local.client = httpx.Client(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout),
                http2=self.http2,
                limits=limits,
                headers=headers,
                follow_redirects=True,
            )

            with self._clients_lock:
                self._all_clients.append(self._local.client)

        return self._local.client

    def request(
        self,
        method: str,
        endpoint: str,
        timeout: Optional[float] = None,
        json: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Send HTTP request

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            timeout: Request timeout (seconds), overrides default
            json: JSON Request body
            params: URL QueryParameters
            **kwargs: Other parameters passed to httpx

        Returns:
            JSON data from response

        Raises:
            OctenAPIError: API returned error
            OctenTimeoutError: Request timeout
            OctenConnectionError: Connection error
        """

        def _make_request() -> Dict[str, Any]:
            try:
                request_timeout = timeout if timeout is not None else self.timeout

                client = self._get_client()

                response = client.request(
                    method=method,
                    url=endpoint,
                    json=json,
                    params=params,
                    timeout=request_timeout,
                    **kwargs,
                )

                return self._handle_response(response)

            except httpx.TimeoutException as e:
                raise OctenTimeoutError(
                    message=f"Request timed out: {str(e)}",
                    timeout=timeout or self.timeout,
                    request_sent=not isinstance(e, (httpx.ConnectTimeout, httpx.PoolTimeout)),
                )
            except httpx.ConnectError as e:
                raise OctenConnectionError(
                    message=f"Connection failed: {str(e)}",
                    request_sent=False,
                )
            except httpx.HTTPError as e:
                raise OctenConnectionError(
                    message=f"HTTP error occurred: {str(e)}",
                    request_sent=True,
                )

        return self._retry_handler.execute(_make_request)

    def stream_request(
        self,
        method: str,
        endpoint: str,
        timeout: Optional[float] = None,
        json: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> "Stream":
        """Send a streaming HTTP request.

        Returns a :class:`~octen.core.streaming.Stream` that lazily opens
        the connection on first iteration.

        Args:
            method: HTTP method (typically POST)
            endpoint: API endpoint path
            timeout: Request timeout (seconds), overrides default
            json: JSON request body
            **kwargs: Other parameters passed to httpx

        Returns:
            Stream iterator yielding StreamEvent objects
        """
        from .streaming import Stream

        client = self._get_client()
        request_timeout = timeout if timeout is not None else self.timeout
        return Stream(
            http_client=client,
            method=method,
            url=endpoint,
            json=json,
            timeout=request_timeout,
            **kwargs,
        )

    def _handle_response(self, response: httpx.Response) -> Dict[str, Any]:
        """Handle HTTP response

        Args:
            response: httpx response object

        Returns:
            JSON data from response

        Raises:
            OctenAPIError: API returned error
            OctenRateLimitError: Rate limit error
            OctenAuthenticationError: Authentication error
        """
        request_id = response.headers.get("x-request-id")

        response_data = self._safe_json(response)

        if response.is_success:
            return validate_success_payload(
                response_data, response.status_code, request_id
            )

        raise make_http_error(
            status_code=response.status_code,
            headers=response.headers,
            payload=response_data,
            raw_text=self._safe_text(response),
            reason_phrase=response.reason_phrase,
            request_id=request_id,
        )

    def _safe_json(self, response: httpx.Response) -> Any:
        """Parse the body as JSON, or None when it is not JSON at all.

        Returns whatever the body decodes to — including a list or a scalar.
        Deciding whether that is acceptable belongs to
        :func:`~octen.core.response.validate_success_payload`.
        """
        try:
            return response.json()
        except Exception:
            return None

    def _safe_text(self, response: httpx.Response) -> str:
        """The body as text, or "" when it cannot be read (an open stream)."""
        try:
            return response.text
        except Exception:
            return ""

    def close(self):
        """Close HTTP clients for all threads and release connection pool resources"""
        with self._clients_lock:
            for client in self._all_clients:
                try:
                    client.close()
                except Exception:
                    pass  # Ignore errors when closing
            self._all_clients.clear()

        if hasattr(self._local, "client"):
            self._local.client = None

    def __enter__(self):
        """Support context manager"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Auto close when exiting context manager"""
        self.close()
