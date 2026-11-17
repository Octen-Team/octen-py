"""Async HTTP client implementation"""

import httpx
from typing import Optional, Dict, Any
from .response import make_http_error, validate_success_payload
from .retry import AsyncRetryHandler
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


class AsyncHTTPClient:
    """Asynchronous HTTP client

    Supports connection pooling, keep-alive, HTTP/2, and automatic retry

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

        # ConfigurationConnection pool
        limits = httpx.Limits(
            max_connections=max_connections,
            max_keepalive_connections=max_keepalive_connections,
            keepalive_expiry=keepalive_expiry,
        )

        try:
            from ..version import __version__
        except ImportError:
            __version__ = "unknown"

        headers = {
            HEADER_API_KEY: api_key,
            HEADER_AUTHORIZATION: f"Bearer {api_key}",
            HEADER_CONTENT_TYPE: "application/json",
            HEADER_USER_AGENT: USER_AGENT_TEMPLATE.format(version=__version__),
        }

        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(timeout),
            http2=http2,
            limits=limits,
            headers=headers,
            follow_redirects=True,
        )

        self._retry_handler = AsyncRetryHandler(
            max_retries=max_retries, retry_after_send=retry_after_send
        )

    async def request(
        self,
        method: str,
        endpoint: str,
        timeout: Optional[float] = None,
        json: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Send async HTTP request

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

        async def _make_request() -> Dict[str, Any]:
            try:
                request_timeout = timeout if timeout is not None else self.timeout

                response = await self._client.request(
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

        return await self._retry_handler.execute_async(_make_request)

    def stream_request(
        self,
        method: str,
        endpoint: str,
        timeout: Optional[float] = None,
        json: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> "AsyncStream":
        """Send a streaming HTTP request.

        Returns an :class:`~octen.core.streaming.AsyncStream` that lazily opens
        the connection on first iteration.

        Args:
            method: HTTP method (typically POST)
            endpoint: API endpoint path
            timeout: Request timeout (seconds), overrides default
            json: JSON request body
            **kwargs: Other parameters passed to httpx

        Returns:
            AsyncStream iterator yielding StreamEvent objects
        """
        from .streaming import AsyncStream

        request_timeout = timeout if timeout is not None else self.timeout
        return AsyncStream(
            http_client=self._client,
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

    async def close(self):
        """Close HTTP client and release connection pool resources"""
        await self._client.aclose()

    async def __aenter__(self):
        """Support async context manager"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Auto close when exiting async context manager"""
        await self.close()
