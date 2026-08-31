"""Search API resource wrapper"""

from typing import Optional, List
from .base import Resource
from ..models.search import (
    SearchRequest,
    SearchResponse,
    SearchOptions,
    BroadSearchRequest,
    BroadSearchResponse,
    HighlightOptions,
    FullContentOptions,
)
from ..utils.constants import ENDPOINT_SEARCH, ENDPOINT_BROAD_SEARCH


class SearchResource(Resource):
    """Search API resource

    Provides web search capabilities
    """

    def search(
        self,
        query: str,
        topic: Optional[str] = None,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        include_text: Optional[List[str]] = None,
        exclude_text: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        format: Optional[str] = None,
        safesearch: Optional[str] = None,
        full_content: Optional[FullContentOptions] = None,
        include_images: Optional[bool] = None,
        include_videos: Optional[bool] = None,
        timeout: Optional[float] = None,
    ) -> SearchResponse:
        """Execute web search

        Args:
            query: Search query string (required, max 500 characters)
            topic: Search category (general/news, default general)
            count: Number of results (1-100, default 5)
            include_domains: List of included domains (max 1200, each ≤60 chars)
            exclude_domains: List of excluded domains (max 1200, each ≤60 chars)
            include_text: List of text that must be included (max 5, each ≤30 chars)
            exclude_text: List of text that must be excluded (max 5, each ≤30 chars)
            language: Languages to filter results by, as a list of ISO 639-1
                codes (e.g. ["en", "ja"]). Supported: ar, de, en, es, fr, hi,
                id, it, ja, ko, nl, pl, pt, ru, th, tr, vi, zh. Empty/omitted =
                no language filter. See https://localizely.com/iso-639-1-list/
            time_basis: Time basis (auto/published/crawled, default auto)
            time_range: Relative time window (day/week/month/year or d/w/m/y)
            start_time: Start time (ISO 8601 format)
            end_time: End time (ISO 8601 format)
            highlight: Highlight options configuration
            format: Content format (text/markdown, default text)
            safesearch: Safesearch level (off/strict, default strict)
            full_content: Full content options configuration
            include_images: Whether to include images in results (default false)
            include_videos: Whether to include videos in results (default false)
            timeout: Request timeout (seconds), overrides default

        Returns:
            SearchResponse: Search response object

        Raises:
            OctenValidationError: ParametersvalidateFailed
            OctenAPIError: API request failed
            OctenTimeoutError: Request timeout

        Example:
            >>> from octen import Octen
            >>> client = Octen(api_key="your-api-key")
            >>> response = client.search.search(
            ...     query="Python programming",
            ...     count=10,
            ...     topic="news"
            ... )
            >>> for result in response.results:
            ...     print(result['title'], result['url'])
        """
        request = SearchRequest(
            query=query,
            topic=topic,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            include_text=include_text,
            exclude_text=exclude_text,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            format=format,
            safesearch=safesearch,
            full_content=full_content,
            include_images=include_images,
            include_videos=include_videos,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_SEARCH,
            json=request.model_dump(exclude_none=True),
            timeout=timeout,
        )

        return SearchResponse(**response_data)

    def simple_search(
        self,
        query: str,
        count: int = 5,
        timeout: Optional[float] = None,
    ) -> SearchResponse:
        """Simplified search interface

        Execute quick search with default parameters

        Args:
            query: Search queryString
            count: Number of results (default 5)
            timeout: Request timeout (seconds)

        Returns:
            SearchResponse: Search response object

        Example:
            >>> response = client.search.simple_search("Python", count=5)
        """
        return self.search(query=query, count=count, timeout=timeout)

    def broad_search(
        self,
        query: str,
        max_queries: Optional[int] = None,
        topic: Optional[str] = None,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        include_text: Optional[List[str]] = None,
        exclude_text: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        format: Optional[str] = None,
        safesearch: Optional[str] = None,
        full_content: Optional[FullContentOptions] = None,
        include_images: Optional[bool] = None,
        include_videos: Optional[bool] = None,
        timeout: Optional[float] = None,
    ) -> BroadSearchResponse:
        """Execute a broad multi-angle web search.

        Decomposes ``query`` into up to ``max_queries`` related sub-queries,
        searches them concurrently, and returns results grouped per sub-query
        (not deduplicated) for comprehensive coverage. All other parameters are
        the per-sub-query :class:`SearchOptions` and behave exactly as in
        :meth:`search`.

        Best for questions that span multiple subtopics where a single
        :meth:`search` only reaches a few: comparisons across many sources
        (pricing, products, vendors), surveys and deeper research, and
        multi-angle questions. Pass the user's question as ``query`` as-is —
        Octen generates the sub-queries — rather than pre-splitting it; raise
        ``max_queries`` toward 30 for broader coverage, lower for a tighter
        search. Use :meth:`search` for a single focused query.

        Args:
            query: Original search query (required, max 500 characters)
            max_queries: Upper bound on sub-queries generated (1-30, default 5)
            topic: Search category (general/news, default general)
            count: Number of results per sub-query (1-100, default 5)
            include_domains: List of included domains (max 1200, each ≤60 chars)
            exclude_domains: List of excluded domains (max 1200, each ≤60 chars)
            include_text: List of text that must be included (max 5, each ≤30 chars)
            exclude_text: List of text that must be excluded (max 5, each ≤30 chars)
            language: Languages to filter results by, as a list of ISO 639-1
                codes (e.g. ["en", "ja"]). Supported: ar, de, en, es, fr, hi,
                id, it, ja, ko, nl, pl, pt, ru, th, tr, vi, zh. Empty/omitted =
                no language filter. See https://localizely.com/iso-639-1-list/
            time_basis: Time basis (auto/published/crawled, default auto)
            time_range: Relative time window (day/week/month/year or d/w/m/y)
            start_time: Start time (ISO 8601 format)
            end_time: End time (ISO 8601 format)
            highlight: Highlight options configuration
            format: Content format (text/markdown, default text)
            safesearch: Safesearch level (off/strict, default strict)
            full_content: Full content options configuration
            include_images: Whether to include images in results (default false)
            include_videos: Whether to include videos in results (default false)
            timeout: Request timeout (seconds), overrides default

        Returns:
            BroadSearchResponse: response with ``queries`` and ``search_results``

        Raises:
            OctenValidationError: Parameter validation failed
            OctenAPIError: API request failed
            OctenTimeoutError: Request timeout

        Example:
            >>> from octen import Octen
            >>> client = Octen(api_key="your-api-key")
            >>> response = client.search.broad_search(
            ...     query="compare cloud GPU pricing across providers",
            ...     max_queries=5,
            ...     count=10,
            ... )
            >>> for group in response.search_results:
            ...     print(group["query"], len(group["results"]))
        """
        options = SearchOptions(
            topic=topic,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            include_text=include_text,
            exclude_text=exclude_text,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            format=format,
            safesearch=safesearch,
            full_content=full_content,
            include_images=include_images,
            include_videos=include_videos,
        )
        # Omit search_options entirely when no per-query option was set, so the
        # server applies its defaults instead of receiving an empty object.
        has_options = bool(options.model_dump(exclude_none=True))
        request = BroadSearchRequest(
            query=query,
            max_queries=max_queries,
            search_options=options if has_options else None,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_BROAD_SEARCH,
            json=request.model_dump(exclude_none=True),
            timeout=timeout,
        )

        return BroadSearchResponse(**response_data)
