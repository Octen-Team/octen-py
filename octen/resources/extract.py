"""Extract API resource wrapper"""

from typing import Optional, List
from .base import Resource
from ..models.extract import ExtractRequest, ExtractResponse
from ..utils.constants import ENDPOINT_EXTRACT


class ExtractResource(Resource):
    """Extract API resource.

    Fetch and parse one or more URLs into structured content (title, full
    page text, highlights, media). Each request accepts 1-20 URLs and is
    served in a single upstream batch.

    Example::

        from octen import Octen

        with Octen(api_key="your-api-key") as client:
            response = client.extract.extract(
                urls=["https://example.com", "https://octen.ai"],
                format="markdown",
                include_images=True,
            )
            for item in response.items:
                print(item.url, item.status, item.title)
    """

    def extract(
        self,
        urls: List[str],
        format: Optional[str] = None,
        max_age_seconds: Optional[int] = None,
        query: Optional[str] = None,
        timeout: Optional[int] = None,
        include_images: Optional[bool] = None,
        include_videos: Optional[bool] = None,
        include_audio: Optional[bool] = None,
        request_timeout: Optional[float] = None,
    ) -> ExtractResponse:
        """Extract structured content from one or more URLs.

        Args:
            urls: List of URLs to extract (1-20, each ≤ 2048 chars).
            format: Content format (``"text"`` or ``"markdown"``, default ``"markdown"``).
            max_age_seconds: Cache window in seconds (non-negative). The server
                             clamps values into ``[300, 31_536_000]`` (5 min – 1 year)
                             and defaults to ``86400`` (24h) when omitted.
            query: Optional query string for highlight extraction (max 500 chars).
                   When set, each result includes ``highlights`` snippets.
            timeout: Per-URL upstream fetch timeout in seconds (1-60, default 30).
                     Bounds how long the server will wait for any single URL.
            include_images: Return image objects, and ``cover_image`` when the
                page has one (default False). The page favicon is returned by
                default when available, independent of this flag.
            include_videos: Return video objects (default False).
            include_audio: Return audio objects (default False).
            request_timeout: HTTP socket timeout for the local SDK → Octen call,
                             in seconds. Distinct from the upstream ``timeout``
                             above: ``timeout`` rides in the JSON body and bounds
                             a per-URL fetch on the server, while
                             ``request_timeout`` is enforced by ``httpx`` on this
                             side. Set ``request_timeout >= timeout +
                             network_overhead`` so the client doesn't cancel
                             before the server can reply.

        Returns:
            ExtractResponse: Extract response object.

        Raises:
            OctenValidationError: parameter validation failed
            OctenAPIError: API request failed
            OctenTimeoutError: request timeout

        Example:
            >>> from octen import Octen
            >>> client = Octen(api_key="your-api-key")
            >>> response = client.extract.extract(
            ...     urls=["https://example.com"],
            ...     include_images=True,
            ... )
            >>> for item in response.items:
            ...     print(item.url, item.status, item.title)
        """
        request = self._build_request(
            ExtractRequest,
            "extract",
            urls=urls,
            format=format,
            max_age_seconds=max_age_seconds,
            query=query,
            timeout=timeout,
            include_images=include_images,
            include_videos=include_videos,
            include_audio=include_audio,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_EXTRACT,
            json=request.model_dump(exclude_none=True, mode="json"),
            timeout=request_timeout,
        )

        return self._parse_response(ExtractResponse, "extract", response_data)

    def simple_extract(
        self,
        url: str,
        request_timeout: Optional[float] = None,
    ) -> ExtractResponse:
        """Simplified extract for a single URL with default parameters.

        Args:
            url: URL to extract.
            request_timeout: HTTP request timeout in seconds.

        Returns:
            ExtractResponse: Extract response object.

        Example:
            >>> response = client.extract.simple_extract("https://example.com")
            >>> print(response.items[0].title)
        """
        return self.extract(urls=[url], request_timeout=request_timeout)
