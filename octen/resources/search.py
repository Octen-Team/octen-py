"""Search API resource wrapper"""

from typing import Optional, List
from ..core.json_body import json_body
from .base import Resource
from ..models.search import (
    UserLocation,
    SearchRequest,
    SearchResponse,
    SearchOptions,
    PremierSearchRequest,
    BroadSearchRequest,
    BroadSearchResponse,
    NewsSearchRequest,
    PulseSearchRequest,
    PulseSearchResponse,
    NewsSearchResponse,
    BusinessSearchRequest,
    BusinessSearchResponse,
    HighlightOptions,
    FullContentOptions,
    SubjectsOptions,
    EntitiesOptions,
    BusinessRecordOptions,
)
from ..utils.constants import (
    ENDPOINT_SEARCH,
    ENDPOINT_SEARCH_PREMIER,
    ENDPOINT_BROAD_SEARCH,
    ENDPOINT_NEWS_SEARCH,
    ENDPOINT_PULSE_SEARCH,
    ENDPOINT_BUSINESS_SEARCH,
)


class SearchResource(Resource):
    """Search API resource

    Provides web search capabilities
    """

    def search(
        self,
        query: str,
        *,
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
        timeout: Optional[float] = None,
        result_type: Optional[str] = None,
        user_location: Optional[UserLocation] = None,
    ) -> SearchResponse:
        """Execute web search

        Args:
            query: Search query string (required, max 1000 characters)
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
            user_location: Keyword-only. The approximate location of the user
            timeout: Request timeout (seconds), overrides default
            result_type: Keyword-only. ``standard`` (default) returns results as
                your parameters specify; ``dynamic`` returns only relevant
                results, up to ``count``, and adjusts highlight length per
                result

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
            ... )
            >>> for result in response.results:
            ...     print(result['title'], result['url'])
        """
        request = self._build_request(
            SearchRequest,
            "search",
            query=query,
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
            result_type=result_type,
            user_location=user_location,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(SearchResponse, "search", response_data)

    def search_premier(
        self,
        query: str,
        result_type: Optional[str] = None,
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
        timeout: Optional[float] = None,
        *,
        user_location: Optional[UserLocation] = None,
    ) -> SearchResponse:
        """Web Search Premier: deeper retrieval and reranking.

        Takes the same parameters as :meth:`search` and
        returns the same response shape; it differs in endpoint, retrieval
        depth and billing. ``result_type="dynamic"`` returns only relevant
        results, up to ``count``, and adjusts highlight length per result.

        Args:
            query: Search query string (required, max 1000 characters)
            result_type: ``standard`` (default) or ``dynamic``
            count: Number of results (1-100, default 5); the maximum when
                ``result_type`` is ``dynamic``
            include_domains: List of included domains (max 1200, each ≤60 chars)
            exclude_domains: List of excluded domains (max 1200, each ≤60 chars)
            include_text: List of text that must be included (max 5, each ≤30 chars)
            exclude_text: List of text that must be excluded (max 5, each ≤30 chars)
            language: Languages to filter results by, as ISO 639-1 codes
            time_basis: Time basis (auto/published/crawled, default auto)
            time_range: Relative time window (day/week/month/year or d/w/m/y)
            start_time: Start time (ISO 8601 format)
            end_time: End time (ISO 8601 format)
            highlight: Highlight options configuration
            format: Content format (text/markdown, default text)
            safesearch: Safesearch level (off/strict, default strict)
            full_content: Full content options configuration
            include_images: Whether to include images in results (default false)
            user_location: Keyword-only. The approximate location of the user
            timeout: Request timeout (seconds), overrides default

        Returns:
            SearchResponse: Search response object

        Raises:
            OctenValidationError: Parameter validation failed
            OctenAPIError: API request failed
            OctenTimeoutError: Request timeout

        Example:
            >>> response = client.search.search_premier(
            ...     query="latest guidance on EU AI Act compliance",
            ...     result_type="dynamic",
            ...     count=10,
            ... )
            >>> for result in response.results:
            ...     print(result["title"], result["url"])
        """
        request = self._build_request(
            PremierSearchRequest,
            "search_premier",
            query=query,
            result_type=result_type,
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
            user_location=user_location,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_SEARCH_PREMIER,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(SearchResponse, "search_premier", response_data)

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

    def news_search(
        self,
        query: str,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        full_content: Optional[FullContentOptions] = None,
        subjects: Optional[SubjectsOptions] = None,
        timeout: Optional[float] = None,
    ) -> NewsSearchResponse:
        """Search recent news.

        Returns ranked articles and ``subjects`` -- the coverage grouped into
        storylines, each with a summary and the span it covers, so "what
        happened with X" is answerable without reading every article.

        Unlike :meth:`search`, it does not take ``include_text``/``exclude_text``,
        ``format``, ``safesearch`` or ``include_images``.

        Args:
            query: Search query (max 500 chars)
            count: Number of results (1-100)
            include_domains: Only return results from these domains
            exclude_domains: Drop results from these domains
            language: ISO 639-1 codes to filter by
            time_basis: auto/published/crawled
            time_range: day/week/month/year or d/w/m/y
            start_time: ISO 8601 lower bound
            end_time: ISO 8601 upper bound
            highlight: Highlight options
            full_content: Full content options
            subjects: Storyline clustering; omit for the server default (on)
            timeout: Request timeout in seconds

        Returns:
            NewsSearchResponse: articles plus storylines

        Example:
            >>> r = client.search.news_search("EU AI Act enforcement", time_range="week")
            >>> for s in r.subjects:
            ...     print(s["name"], s["summary"])
        """
        request = self._build_request(
            NewsSearchRequest,
            "news_search",
            query=query,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            full_content=full_content,
            subjects=subjects,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_NEWS_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(NewsSearchResponse, "news_search", response_data)

    def business_search(
        self,
        query: str,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        full_content: Optional[FullContentOptions] = None,
        entities: Optional[EntitiesOptions] = None,
        timeout: Optional[float] = None,
        *,
        records: Optional[BusinessRecordOptions] = None,
    ) -> BusinessSearchResponse:
        """Look up a company or a person.

        Returns the companies and people behind the query as entity cards --
        profile, identifiers, financial metrics, key people, career history,
        recent announcements -- alongside the ranked sources. Name two
        companies in one query and each gets a card with the same fields.
        Matching passages from SEC filings come back as ``records`` (on by
        default).

        The domain and language filters narrow the ranked results only; the
        time filters narrow the ranked results and the records. None narrows
        the cards.

        Args:
            query: Search query (max 500 chars)
            count: Number of results (1-100)
            include_domains: Only return results from these domains
            exclude_domains: Drop results from these domains
            language: ISO 639-1 codes to filter by
            time_basis: auto/published/crawled
            time_range: day/week/month/year or d/w/m/y
            start_time: ISO 8601 lower bound
            end_time: ISO 8601 upper bound
            highlight: Highlight options
            full_content: Full content options
            entities: Card options; omit for the server default (on)
            timeout: Request timeout in seconds
            records: Keyword-only. SEC filing record options; omit for the
                server default (on, 5 records, all sources)

        Returns:
            BusinessSearchResponse: ranked results, entity cards and records

        Example:
            >>> r = client.search.business_search("compare Stripe and Adyen")
            >>> for e in r.entities:
            ...     print(e["name"], e.get("summary"))
        """
        request = self._build_request(
            BusinessSearchRequest,
            "business_search",
            query=query,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            full_content=full_content,
            entities=entities,
            records=records,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_BUSINESS_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            BusinessSearchResponse, "business_search", response_data
        )

    def pulse_search(
        self,
        query: str,
        mode: Optional[str] = None,
        count: Optional[int] = None,
        safesearch: Optional[str] = None,
        include_images: Optional[bool] = None,
        highlight: Optional[HighlightOptions] = None,
        full_content: Optional[FullContentOptions] = None,
        timeout: Optional[float] = None,
    ) -> PulseSearchResponse:
        """Predict the URL a query most likely means.

        One inference replaces query understanding, recall and ranking, so this
        answers in about 10ms for a fraction of the cost. For official docs,
        API references, help centres and sites you could almost name.

        **Not a cheaper substitute for search.** It sees no fresh content and
        takes no filters -- no domains, no language, no time window. News and
        real retrieval still belong to news_search and search.

        In ``lite`` the API returns URLs **without a scheme**
        (``github.com/docs``); they come back as sent, so prepend one before
        fetching. ``standard`` adds highlights, full content and images at
        roughly twice the latency, and is the only mode in which
        ``highlight``, ``full_content`` and ``include_images`` do anything.

        Args:
            query: What to find the destination for (max 500 chars)
            mode: ``lite`` (default) or ``standard``
            count: Results (1-10)
            safesearch: ``off`` or ``strict``
            include_images: Return images; no effect in lite
            highlight: Highlight options; no effect in lite
            full_content: Full content options; no effect in lite
            timeout: Request timeout in seconds

        Returns:
            PulseSearchResponse: ranked destinations

        Example:
            >>> r = client.search.pulse_search("github docs")
            >>> for hit in r.results:
            ...     print(hit["title"], "https://" + hit["url"])
        """
        request = self._build_request(
            PulseSearchRequest,
            "pulse_search",
            query=query,
            mode=mode,
            count=count,
            safesearch=safesearch,
            include_images=include_images,
            highlight=highlight,
            full_content=full_content,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_PULSE_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(PulseSearchResponse, "pulse_search", response_data)

    def broad_search(
        self,
        query: str,
        *,
        max_queries: Optional[int] = None,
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
        timeout: Optional[float] = None,
        result_type: Optional[str] = None,
        user_location: Optional[UserLocation] = None,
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
            query: Original search query (required, max 1000 characters)
            max_queries: Upper bound on sub-queries generated (1-30, default 5)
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
            user_location: Keyword-only. The approximate location of the user
            timeout: Request timeout (seconds), overrides default
            result_type: Keyword-only, applied to every sub-query. ``standard``
                (default) returns results as your parameters specify;
                ``dynamic`` returns only relevant results, up to ``count``,
                and adjusts highlight length per result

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
        options = self._build_request(
            SearchOptions,
            "broad search",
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
            result_type=result_type,
            user_location=user_location,
        )
        # Omit search_options entirely when no per-query option was set, so the
        # server applies its defaults instead of receiving an empty object.
        has_options = bool(options.model_dump(exclude_none=True))
        request = self._build_request(
            BroadSearchRequest,
            "broad search",
            query=query,
            max_queries=max_queries,
            search_options=options if has_options else None,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_BROAD_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            BroadSearchResponse, "broad search", response_data
        )
