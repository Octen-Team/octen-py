"""Search API data models"""

# `Annotated` landed in typing on 3.9; this package still declares 3.8.
# typing_extensions re-exports it and is already a hard dependency of
# pydantic, so importing it from there costs nothing and keeps the
# floor we advertise actually importable.
from typing import TYPE_CHECKING, Optional, List, Dict, Any, Literal
from typing_extensions import Annotated
from pydantic import Field, StringConstraints, field_validator, model_serializer
from .base import OctenBaseModel, OctenRequestModel
from ..utils.constants import (
    TIME_BASIS_OPTIONS,
    TIME_RANGE_OPTIONS,
    FORMAT_OPTIONS,
    SAFESEARCH_OPTIONS,
    PULSE_MODE_OPTIONS,
    RESULT_TYPE_OPTIONS,
)


# Domain / text filter entries are capped at 30 characters each by the API.
# Domains and text filters have different ceilings — 60 characters for a
# hostname, 30 for a substring match — so they cannot share one type. They
# did, at 30, which refused every domain longer than that.
_FilterStr = Annotated[str, StringConstraints(max_length=30)]
_DomainStr = Annotated[str, StringConstraints(max_length=60)]


class HighlightOptions(OctenBaseModel):
    """Highlight options configuration

    Attributes:
        enable: Whether to return highlighted content
        max_tokens: Maximum token count for highlighted content
    """

    enable: bool = Field(True, description="Whether to return highlights")
    max_tokens: int = Field(
        512,
        ge=100,
        le=20000,
        description="Max tokens for highlight",
    )


class FullContentOptions(OctenBaseModel):
    """Full content options configuration

    Attributes:
        enable: Whether to return full content
        max_tokens: Maximum token count for full content
    """

    enable: bool = Field(False, description="Whether to return full content")
    max_tokens: int = Field(
        2048,
        ge=100,
        le=100000,
        description="Max tokens for content",
    )


class SubjectsOptions(OctenRequestModel):
    """Storyline clustering for ``/news-search``.

    Attributes:
        enable: Whether to return storylines (server default: on)
        count: How many storylines to return (1-5)
        max_sub_news: Max supporting articles per storyline (1-20)
    """

    enable: Optional[bool] = Field(None, description="Whether to return storylines")
    count: Optional[int] = Field(None, ge=1, le=5, description="Storylines to return")
    max_sub_news: Optional[int] = Field(
        None, ge=1, le=20, description="Supporting articles per storyline"
    )


class EntitiesOptions(OctenRequestModel):
    """Company and person cards for ``/business-search``.

    The domain, time and language filters never narrow the cards.

    Attributes:
        enable: Whether to return entity cards (server default: on)
        count: How many entities to profile (1-20)
        max_activities: Max recent posts/announcements per entity (1-20)
        max_news: Max news items per entity (1-20)
    """

    enable: Optional[bool] = Field(None, description="Whether to return entity cards")
    count: Optional[int] = Field(None, ge=1, le=20, description="Entities to profile")
    max_activities: Optional[int] = Field(
        None, ge=1, le=20, description="Activities per entity"
    )
    max_news: Optional[int] = Field(None, ge=1, le=20, description="News items per entity")


class BusinessRecordOptions(OctenRequestModel):
    """SEC filing records for ``/business-search``.

    Attributes:
        enable: Whether to return ``data.records`` (server default: on)
        count: Maximum records to return (1-20, server default 5)
        sources: Data sources to search; empty or omitted searches all.
            ``edgar`` is SEC EDGAR filings.
    """

    enable: Optional[bool] = Field(None, description="Whether to return records")
    count: Optional[int] = Field(None, ge=1, le=20, description="Maximum records to return")
    sources: Optional[List[Literal["edgar"]]] = Field(
        None, description="Data sources to search; empty searches all"
    )


class UserLocation(OctenRequestModel):
    """The approximate location of the user.

    Taken by Web Search, Web Search Premier, Broad Search (in
    ``search_options``), Image Search and Place Search.

    Attributes:
        type: The kind of location. The only accepted value is ``approximate``.
        city: Free text city name.
        region: Free text region, such as a state or province.
        country: A two-letter ISO 3166-1 alpha-2 country code, or a country name.
        timezone: An IANA time zone.
    """

    type: Optional[str] = Field(
        None, description="The kind of location. The only accepted value is approximate."
    )
    city: Optional[str] = Field(None, description="Free text city name.")
    region: Optional[str] = Field(
        None, description="Free text region, such as a state or province."
    )
    country: Optional[str] = Field(
        None,
        description="A two-letter ISO 3166-1 alpha-2 country code, or a country name.",
    )
    timezone: Optional[str] = Field(None, description="An IANA time zone.")

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: Optional[str]) -> Optional[str]:
        """Validate location type"""
        if v is not None and v != "approximate":
            raise ValueError('user_location.type must be "approximate"')
        return v


class CommonSearchOptions(OctenRequestModel):
    """Options every search-family endpoint accepts.

    ``/search`` and ``/broad-search`` take these plus the extras on
    :class:`SearchOptions`; ``/news-search`` and ``/business-search`` take only
    these, plus their own block. Kept apart so a parameter added for one
    endpoint is not silently advertised on the others.

    Attributes:
        count: Number of results
        include_domains: List of included domains
        exclude_domains: List of excluded domains
        language: Languages to filter results by (list of ISO 639-1 codes)
        time_basis: Time basis (auto/published/crawled)
        time_range: Relative time window (day/week/month/year or d/w/m/y)
        start_time: Start time (ISO 8601 format)
        end_time: End time (ISO 8601 format)
        highlight: Highlight options
        full_content: Full content options
    """

    count: Optional[int] = Field(
        5,
        ge=1,
        le=100,
        description="Number of results",
    )
    include_domains: Optional[List[_DomainStr]] = Field(
        None,
        max_length=1200,
        description="Include domains (max 1200, each ≤60 chars)",
    )
    exclude_domains: Optional[List[_DomainStr]] = Field(
        None,
        max_length=1200,
        description="Exclude domains (max 1200, each ≤60 chars)",
    )
    language: Optional[List[str]] = Field(
        None,
        description=(
            "Languages to filter results by, as a list of ISO 639-1 codes "
            '(e.g. ["en", "ja"]). Supported: ar, de, en, es, fr, hi, id, it, '
            "ja, ko, nl, pl, pt, ru, th, tr, vi, zh. Empty/omitted = no "
            "language filter. See https://localizely.com/iso-639-1-list/"
        ),
    )
    time_basis: Optional[str] = Field(
        "auto",
        description="Time basis: auto/published/crawled",
    )
    time_range: Optional[str] = Field(
        None,
        description="Relative time window: day/week/month/year or d/w/m/y",
    )
    start_time: Optional[str] = Field(
        None,
        description="Start time ISO 8601",
    )
    end_time: Optional[str] = Field(
        None,
        description="End time ISO 8601",
    )
    highlight: Optional[HighlightOptions] = Field(
        None,
        description="Highlight options",
    )
    full_content: Optional[FullContentOptions] = Field(
        None,
        description="Full content options",
    )

    @field_validator("time_basis")
    @classmethod
    def validate_time_basis(cls, v: Optional[str]) -> Optional[str]:
        """Validate time basis"""
        if v is not None and v not in TIME_BASIS_OPTIONS:
            raise ValueError(f"time_basis must be one of {TIME_BASIS_OPTIONS}")
        return v

    @field_validator("time_range")
    @classmethod
    def validate_time_range(cls, v: Optional[str]) -> Optional[str]:
        """Validate time range"""
        if v is not None and v not in TIME_RANGE_OPTIONS:
            raise ValueError(f"time_range must be one of {TIME_RANGE_OPTIONS}")
        return v


class SearchOptions(CommonSearchOptions):
    """Per-query options for ``/search`` and ``/broad-search``.

    The regular Search API spreads these alongside ``query``; the Broad Search
    API nests them under ``search_options`` so they apply to every generated
    sub-query. Shared here so the two endpoints never drift.

    Attributes:
        result_type: ``standard`` (default) returns results as the parameters
            specify; ``dynamic`` returns only relevant results, up to
            ``count``, and adjusts highlight length per result
        include_text: List of text that must be included
        exclude_text: List of text that must be excluded
        format: Content format (text/markdown)
        safesearch: Safesearch level (off/strict)
        include_images: Whether to include images in results
        user_location: The approximate location of the user
    """

    result_type: Optional[str] = Field(
        None,
        description="Result type: standard/dynamic (server default standard)",
    )
    include_text: Optional[List[_FilterStr]] = Field(
        None,
        max_length=5,
        description="Text that must be included (max 5, each ≤30 chars)",
    )
    exclude_text: Optional[List[_FilterStr]] = Field(
        None,
        max_length=5,
        description="Text that must be excluded (max 5, each ≤30 chars)",
    )
    format: Optional[str] = Field(
        "text",
        description="Format: text/markdown",
    )
    safesearch: Optional[str] = Field(
        "strict",
        description="Safesearch: off/strict",
    )
    include_images: Optional[bool] = Field(
        False,
        description="Whether to include images in results",
    )
    user_location: Optional[UserLocation] = Field(
        None,
        description="The approximate location of the user.",
    )

    @field_validator("result_type")
    @classmethod
    def validate_result_type(cls, v: Optional[str]) -> Optional[str]:
        """Validate result_type"""
        if v is not None and v not in RESULT_TYPE_OPTIONS:
            raise ValueError(f"result_type must be one of {RESULT_TYPE_OPTIONS}")
        return v

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: Optional[str]) -> Optional[str]:
        """Validate format"""
        if v is not None and v not in FORMAT_OPTIONS:
            raise ValueError(f"format must be one of {FORMAT_OPTIONS}")
        return v

    @field_validator("safesearch")
    @classmethod
    def validate_safesearch(cls, v: Optional[str]) -> Optional[str]:
        """Validate safesearch"""
        if v is not None and v not in SAFESEARCH_OPTIONS:
            raise ValueError(f"safesearch must be one of {SAFESEARCH_OPTIONS}")
        return v


class SearchRequest(SearchOptions):
    """Search API request model: a ``query`` plus per-query SearchOptions.

    Attributes:
        query: Search query string (required, max 1000 chars)
        (all other attributes inherited from SearchOptions)
    """

    query: str = Field(
        ...,
        max_length=1000,
        description="Search query",
    )


class PremierSearchRequest(CommonSearchOptions):
    """Web Search Premier request model (``/search-premier``).

    The same fields as :class:`SearchRequest`, restated rather than
    inherited so the two endpoints can diverge without touching the body
    ``search()`` sends.

    Attributes:
        query: Search query string (required, max 1000 chars)
        result_type: ``standard`` (default) returns results as the parameters
            specify; ``dynamic`` returns only relevant results, up to
            ``count``, and adjusts highlight length per result
        include_text: List of text that must be included
        exclude_text: List of text that must be excluded
        format: Content format (text/markdown)
        safesearch: Safesearch level (off/strict)
        include_images: Whether to include images in results
        user_location: The approximate location of the user
    """

    query: str = Field(
        ...,
        max_length=1000,
        description="Search query",
    )
    result_type: Optional[str] = Field(
        None,
        description="Result type: standard/dynamic (server default standard)",
    )
    include_text: Optional[List[_FilterStr]] = Field(
        None,
        max_length=5,
        description="Text that must be included (max 5, each ≤30 chars)",
    )
    exclude_text: Optional[List[_FilterStr]] = Field(
        None,
        max_length=5,
        description="Text that must be excluded (max 5, each ≤30 chars)",
    )
    format: Optional[str] = Field(
        "text",
        description="Format: text/markdown",
    )
    safesearch: Optional[str] = Field(
        "strict",
        description="Safesearch: off/strict",
    )
    include_images: Optional[bool] = Field(
        False,
        description="Whether to include images in results",
    )
    user_location: Optional[UserLocation] = Field(
        None,
        description="The approximate location of the user.",
    )

    @field_validator("result_type")
    @classmethod
    def validate_result_type(cls, v: Optional[str]) -> Optional[str]:
        """Validate result_type"""
        if v is not None and v not in RESULT_TYPE_OPTIONS:
            raise ValueError(f"result_type must be one of {RESULT_TYPE_OPTIONS}")
        return v

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: Optional[str]) -> Optional[str]:
        """Validate format"""
        if v is not None and v not in FORMAT_OPTIONS:
            raise ValueError(f"format must be one of {FORMAT_OPTIONS}")
        return v

    @field_validator("safesearch")
    @classmethod
    def validate_safesearch(cls, v: Optional[str]) -> Optional[str]:
        """Validate safesearch"""
        if v is not None and v not in SAFESEARCH_OPTIONS:
            raise ValueError(f"safesearch must be one of {SAFESEARCH_OPTIONS}")
        return v


class BroadSearchOptions(SearchOptions):
    """Search options applied to each Broad Search sub-query.

    Shares the same parameters and defaults as the Web Search API, except that
    ``count`` defaults to 10.
    """

    count: Optional[int] = Field(
        10,
        ge=1,
        le=100,
        description="Number of results",
    )


if TYPE_CHECKING:
    # A SearchOptions is accepted too, so type checkers must allow it.
    _BroadOptions = SearchOptions
else:
    _BroadOptions = BroadSearchOptions


class BroadSearchRequest(OctenRequestModel):
    """Broad Search API request model.

    Decomposes ``query`` into up to ``max_queries`` sub-queries, searches them
    concurrently, and returns results grouped per sub-query. ``search_options``
    carries the same per-query parameters as the Web Search API.

    Attributes:
        query: Original search query (required, max 1000 chars)
        max_queries: Upper bound on the number of sub-queries, not a target
            (1-30, default 10)
        search_options: Options applied to each sub-query. An unset
            ``count`` is not sent.
    """

    query: str = Field(
        ...,
        max_length=1000,
        description="Original search query",
    )
    max_queries: Optional[int] = Field(
        None,
        ge=1,
        le=30,
        description="Upper bound on the number of sub-queries, not a target (1-30)",
    )
    search_options: Optional[_BroadOptions] = Field(
        None,
        description="Search options applied to each sub-query",
    )

    @field_validator("search_options", mode="before")
    @classmethod
    def _copy_search_options(cls, value: Any) -> Any:
        # An unset count takes the Broad Search default; every other value is kept.
        if not isinstance(value, SearchOptions):
            return value
        known = set(BroadSearchOptions.model_fields)
        fields = {name: item for name, item in value if name in known}
        if "count" not in value.model_fields_set:
            fields.pop("count", None)
        options = BroadSearchOptions.model_construct(value.model_fields_set & set(fields), **fields)
        # model_construct fills in defaults; a field the caller deleted stays deleted.
        for name in known - set(fields) - {"count"}:
            delattr(options, name)
        return options

    # An unset count is left to the API, which applies its own default.
    @model_serializer(mode="wrap")
    def _omit_unset_count(self, handler):
        data = handler(self)
        options = self.search_options
        if isinstance(options, SearchOptions) and "count" not in options.model_fields_set:
            data.get("search_options", {}).pop("count", None)
        return data


class NewsSearchRequest(CommonSearchOptions):
    """News Search API request model.

    Takes the common options plus ``subjects``; ``/news-search`` does not take
    ``include_text``/``exclude_text``, ``format``, ``safesearch`` or
    ``include_images``, which is why this extends CommonSearchOptions rather
    than SearchOptions.

    Attributes:
        query: Search query
        subjects: Storyline clustering options
    """

    query: str = Field(..., max_length=500, description="Search query")
    subjects: Optional[SubjectsOptions] = Field(
        None, description="Storyline clustering options"
    )


class BusinessSearchRequest(CommonSearchOptions):
    """Business Search API request model.

    Takes the common options plus ``entities`` and ``records``; see
    NewsSearchRequest for why this extends CommonSearchOptions.

    Attributes:
        query: Search query
        entities: Company and person card options
        records: SEC filing record options
    """

    query: str = Field(..., max_length=500, description="Search query")
    entities: Optional[EntitiesOptions] = Field(
        None, description="Company and person card options"
    )
    records: Optional[BusinessRecordOptions] = Field(
        None, description="SEC filing record options"
    )


class PulseSearchRequest(OctenRequestModel):
    """Pulse Search API request model.

    Flat like the rest of the family, but sharing almost none of it: a
    destination predictor takes no domain, text, time or language filter, and
    ``count`` tops out an order of magnitude lower. Hence
    :class:`OctenRequestModel` rather than :class:`CommonSearchOptions`, which
    would have offered seven filters the endpoint ignores.

    Attributes:
        query: What to find the destination for (max 500 chars)
        mode: ``lite`` or ``standard``
        count: Results (1-10)
        safesearch: Safesearch level (off/strict)
        include_images: Whether to return images; no effect in ``lite``
        highlight: Highlight options; no effect in ``lite``
        full_content: Full content options; no effect in ``lite``
    """

    query: str = Field(..., max_length=500, description="What to find the destination for")
    mode: Optional[str] = Field(None, description="Mode: lite/standard")
    count: Optional[int] = Field(None, ge=1, le=10, description="Results (1-10)")
    safesearch: Optional[str] = Field(None, description="Safesearch: off/strict")
    include_images: Optional[bool] = Field(
        None, description="Return images; no effect in lite"
    )
    highlight: Optional[HighlightOptions] = Field(
        None, description="Highlight options; no effect in lite"
    )
    full_content: Optional[FullContentOptions] = Field(
        None, description="Full content options; no effect in lite"
    )

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: Optional[str]) -> Optional[str]:
        """Validate mode"""
        if v is not None and v not in PULSE_MODE_OPTIONS:
            raise ValueError(f"mode must be one of {PULSE_MODE_OPTIONS}")
        return v

    @field_validator("safesearch")
    @classmethod
    def validate_safesearch(cls, v: Optional[str]) -> Optional[str]:
        """Validate safesearch"""
        if v is not None and v not in SAFESEARCH_OPTIONS:
            raise ValueError(f"safesearch must be one of {SAFESEARCH_OPTIONS}")
        return v


class SearchResult(OctenBaseModel):
    """Search result item

    Attributes:
        title: Page title
        url: Page URL
        highlight: Highlighted summary (when highlight.enable is true)
        full_content: Full content (when full_content.enable is true)
        authors: Author information
        time_published: Published time
        time_last_crawled: Last crawled time
        favicon: Page favicon URL
        cover_image: Cover image URL (when include_images is true)
        images: Image URLs found on the page (when include_images is true)
        videos: Video URLs found on the page, when the API returns any
    """

    title: str = Field(..., description="Title")
    url: str = Field(..., description="URL")
    highlight: Optional[str] = Field(None, description="Highlighted summary")
    full_content: Optional[str] = Field(None, description="Full content")
    authors: Optional[str] = Field(None, description="Authors")
    time_published: Optional[str] = Field(None, description="Published time")
    time_last_crawled: Optional[str] = Field(None, description="Last crawled time")
    favicon: Optional[str] = Field(None, description="Favicon URL")
    cover_image: Optional[str] = Field(None, description="Cover image URL")
    images: Optional[List[str]] = Field(None, description="Image URLs")
    videos: Optional[List[str]] = Field(None, description="Video URLs")


class SearchResponse(OctenBaseModel):
    """Search API response model

    Attributes:
        code: Response code (0 for success)
        msg: Response message
        data: Response data
        meta: Metadata (includes usage, latency, etc.)
    """

    code: int = Field(..., description="Response code")
    msg: str = Field(..., description="Response message")
    data: Dict[str, Any] = Field(..., description="Response data")
    meta: Dict[str, Any] = Field(..., description="Metadata")

    @property
    def results(self) -> List[Dict[str, Any]]:
        """GetList of search results"""
        return self.data.get("results", [])

    @property
    def query(self) -> Optional[str]:
        """GetQueryString"""
        return self.data.get("query")

    @property
    def usage(self) -> Optional[Dict[str, Any]]:
        """GetUsage information"""
        return self.meta.get("usage")

    @property
    def latency(self) -> Optional[Dict[str, Any]]:
        """Get latency information"""
        return self.meta.get("latency")

    @property
    def warning(self) -> Optional[str]:
        """Get warning messages"""
        return self.meta.get("warning")


class NewsSearchResponse(SearchResponse):
    """News Search API response model.

    Same envelope as Search, plus the storylines. Read those first: they are
    the summary of the articles that follow.
    """

    @property
    def subjects(self) -> List[Dict[str, Any]]:
        """Storylines, each with a summary and the span it covers.

        Empty when ``subjects.enable`` was false or nothing clustered.
        """
        return self.data.get("subjects", [])


class BusinessSearchResponse(SearchResponse):
    """Business Search API response model.

    Same envelope as Search, plus the entity cards and the SEC filing
    records. Those carry what the ranked results would otherwise have to be
    read for.
    """

    @property
    def entities(self) -> List[Dict[str, Any]]:
        """Company and person cards.

        Empty when ``entities.enable`` was false or nothing was identified.
        """
        return self.data.get("entities", [])

    @property
    def records(self) -> List[Dict[str, Any]]:
        """Passages from SEC filings that match the query.

        Each has ``source`` (``edgar``), ``title``, ``url``, ``time_published``,
        ``highlight`` / ``full_content`` when enabled, ``facts`` (varies by
        form type) and ``entities``: the companies and people involved, each
        with ``type``, ``role`` (``issuer``/``filer``), ``name`` and, for
        companies, ``identifiers`` (``sec_cik``, ``stock_ticker``). Not
        deduplicated against ``results``; empty when ``records.enable`` was
        false or nothing matched.
        """
        return self.data.get("records", [])


class PulseSearchResponse(SearchResponse):
    """Pulse Search API response model.

    Same envelope as Search. In ``lite`` only ``title`` and ``url`` are
    populated on each result, and **the URL carries no scheme** --
    ``github.com/docs``, not ``https://github.com/docs``. It is returned as the
    API sent it; prepend a scheme before fetching.

    ``meta.usage`` adds ``billed_mode``.
    """

    @property
    def billed_mode(self) -> Optional[str]:
        """Which mode was billed, ``lite`` or ``standard``."""
        return (self.usage or {}).get("billed_mode")


class BroadSearchResponse(OctenBaseModel):
    """Broad Search API response model.

    Attributes:
        code: Response code (0 for success)
        msg: Response message
        data: Response data (query, queries, search_results)
        meta: Metadata (usage, latency, warning)
    """

    # Tolerant envelope (matches Image/Video search): the live success payload
    # may omit code/msg/meta, so only `data` is required.
    code: Optional[int] = Field(None, description="Response code")
    msg: Optional[str] = Field(None, description="Response message")
    data: Dict[str, Any] = Field(..., description="Response data")
    meta: Optional[Dict[str, Any]] = Field(None, description="Metadata")

    @property
    def query(self) -> Optional[str]:
        """Get the original query"""
        return self.data.get("query")

    @property
    def queries(self) -> List[str]:
        """Get the generated sub-queries"""
        return self.data.get("queries", [])

    @property
    def search_results(self) -> List[Dict[str, Any]]:
        """Get the per-sub-query result groups ({query, results, latency})"""
        return self.data.get("search_results", [])

    @property
    def usage(self) -> Optional[Dict[str, Any]]:
        """Get usage information"""
        return (self.meta or {}).get("usage")

    @property
    def latency(self) -> Optional[Dict[str, Any]]:
        """Get latency information"""
        return (self.meta or {}).get("latency")

    @property
    def warning(self) -> Optional[str]:
        """Get warning messages"""
        return (self.meta or {}).get("warning")
