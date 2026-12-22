"""Extract API resource wrapper"""

from typing import Any, Dict, Optional, List, Union
from ..core.json_body import json_body
from .base import Resource
from ..models.extract import (
    ExtractBrandOptions,
    ExtractHTMLOptions,
    ExtractLinksOptions,
    ExtractRequest,
    ExtractResponse,
)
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

    For a mixed batch where some sites may be hard (anti-bot, JS-heavy),
    pass ``mode="auto"`` and raise ``timeout``::

        response = client.extract.extract(
            urls=urls,
            mode="auto",
            timeout=60,
            request_timeout=90.0,
        )
        print(response.standard_urls, response.advanced_urls)  # billing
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
        mode: Optional[str] = None,
        include_links: Optional[Union[ExtractLinksOptions, Dict[str, Any]]] = None,
        include_html: Optional[Union[ExtractHTMLOptions, Dict[str, Any]]] = None,
        include_brand: Optional[Union[ExtractBrandOptions, Dict[str, Any]]] = None,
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
                     ``mode="advanced"`` / ``"auto"`` are slower; raise it
                     (e.g. to 60).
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
                             before the server can reply. With
                             ``mode="advanced"`` / ``"auto"`` and
                             ``timeout=60``, use e.g. ``request_timeout=90``.
            mode: Extraction mode, ``"standard"`` / ``"advanced"`` /
                  ``"auto"``. ``None`` omits it and the server uses
                  ``"standard"``.

                  - ``"standard"``: fastest and cheapest; right for ordinary
                    sites (news, blogs, docs, product pages, static sites).
                    On login-walled, JS-heavy or anti-bot sites it may return
                    empty or skeletal content and still report ``"success"``.
                  - ``"advanced"``: highest success rate; real-browser
                    rendering with stronger anti-bot handling, slower and
                    2.5x the price. For known hard sites: anti-bot/WAF, SPAs,
                    Reddit / X / LinkedIn, ResearchGate, dynamic content.
                  - ``"auto"``: picks per URL, escalating to advanced only
                    where needed; each URL is billed at the mode it used. For
                    mixed batches when you can't tell which URLs are hard.

                  If a standard result failed or came back empty/skeletal
                  (``page_structure.primary == "No Main Content"``, or very
                  short content), retry just those URLs with ``"advanced"``.
                  Each item's ``resolved_mode`` shows the mode used; billing
                  is ``response.successful_by_mode``.
            include_links: Return each page's links on ``item.links``.
                  An :class:`~octen.models.extract.ExtractLinksOptions` or a
                  dict ``{"scope": "prefer_internal" | "prefer_external",
                  "max_links": 1-1000}``; ``{}`` uses the server defaults
                  (``prefer_internal``, 200).
            include_html: Return each successful page's HTML on
                  ``item.html.content``. An
                  :class:`~octen.models.extract.ExtractHTMLOptions` or a dict
                  ``{"type": "raw" | "sanitized"}``: ``"raw"`` (the default;
                  ``{}`` means the same) is the HTML as fetched, and
                  ``"sanitized"`` removes scripts and script-related content
                  such as inline event handlers. Up to 10 MiB per
                  URL (cut beyond that) and 50 MiB per request; a page without
                  HTML has ``item.html is None`` and the reason in
                  ``response.warning``. The response is read into memory
                  whole, so raise ``request_timeout`` for large batches.
            include_brand: Return the brand information detected on each
                  successful page on ``item.brand``: name, color scheme, logo,
                  colors, fonts and the detection confidence. An
                  :class:`~octen.models.extract.ExtractBrandOptions` or
                  ``{}``. Detection can take longer, so raise ``timeout``
                  accordingly. A page without a brand has ``item.brand is
                  None``, and ``response.warning`` names its URL.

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
            mode=mode,
            include_links=include_links,
            include_html=include_html,
            include_brand=include_brand,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_EXTRACT,
            json=json_body(request, exclude_none=True),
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
