"""Extract API data models"""

from typing import Optional, List, Dict, Any, Literal
from pydantic import Field, field_validator
from .base import OctenBaseModel, OctenRequestModel
from ..core.exceptions import OctenAPIError
from ..utils.constants import (
    EXTRACT_MAX_URLS,
    EXTRACT_MAX_URL_LENGTH,
    EXTRACT_MAX_QUERY_LENGTH,
    EXTRACT_MIN_TIMEOUT,
    EXTRACT_MAX_TIMEOUT,
    EXTRACT_MIN_CACHE_WINDOW_SECONDS,
    EXTRACT_DEFAULT_CACHE_WINDOW_SECONDS,
    EXTRACT_DEFAULT_TIMEOUT,
    EXTRACT_MODE_OPTIONS,
    EXTRACT_LINK_SCOPE_OPTIONS,
    EXTRACT_MIN_MAX_LINKS,
    EXTRACT_MAX_MAX_LINKS,
    EXTRACT_HTML_TYPE_OPTIONS,
    FORMAT_OPTIONS,
)


class ExtractLinksOptions(OctenRequestModel):
    """Link collection options for ``ExtractRequest.include_links``.

    Use it to discover a site's pages or follow outbound references. An empty
    object (``ExtractLinksOptions()`` or ``{}``) turns link collection on with
    the server defaults. Unknown keys raise ``ValidationError`` (typo guard).

    Attributes:
        scope: Ordering of the returned links. ``"prefer_internal"`` (server
            default) lists same-site links first; ``"prefer_external"`` lists
            links to other registered domains first. Within each group, page
            order is kept.
        max_links: Cap on the number of links returned (1-1000, server default
            200). Out-of-range values are a 400 on the server (not clamped),
            so they are rejected client-side.
    """

    scope: Optional[str] = Field(
        None,
        description="Link ordering: prefer_internal/prefer_external (default prefer_internal)",
    )
    max_links: Optional[int] = Field(
        None,
        ge=EXTRACT_MIN_MAX_LINKS,
        le=EXTRACT_MAX_MAX_LINKS,
        description=(
            f"Maximum links returned "
            f"({EXTRACT_MIN_MAX_LINKS}-{EXTRACT_MAX_MAX_LINKS}, default 200)"
        ),
    )

    @field_validator("scope")
    @classmethod
    def validate_scope(cls, v: Optional[str]) -> Optional[str]:
        """Validate scope."""
        if v is not None and v not in EXTRACT_LINK_SCOPE_OPTIONS:
            raise ValueError(f"scope must be one of {EXTRACT_LINK_SCOPE_OPTIONS}")
        return v


class ExtractHTMLOptions(OctenRequestModel):
    """Options for ``ExtractRequest.include_html``.

    Returns each successful page's HTML on ``ExtractItem.html``. An empty
    object (``ExtractHTMLOptions()`` or ``{}``) means ``type="raw"``. Unknown
    keys raise ``ValidationError`` (typo guard).

    Attributes:
        type: ``"raw"`` (server default) returns the HTML as fetched;
            ``"sanitized"`` removes scripts and script-related content such as
            inline event handlers, and keeps everything else.
    """

    type: Optional[str] = Field(
        None,
        description="Which HTML to return: raw/sanitized (default raw)",
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: Optional[str]) -> Optional[str]:
        """Validate type."""
        if v is not None and v not in EXTRACT_HTML_TYPE_OPTIONS:
            raise ValueError(f"type must be one of {EXTRACT_HTML_TYPE_OPTIONS}")
        return v


class ExtractBrandOptions(OctenRequestModel):
    """Options for ``ExtractRequest.include_brand``.

    There are no fields: an empty object (``ExtractBrandOptions()`` or ``{}``)
    turns brand detection on. Unknown keys raise ``ValidationError`` (typo
    guard).
    """


class ExtractRequest(OctenRequestModel):
    """Extract API request model.

    Unknown kwargs raise ``ValidationError`` at construction (typo guard).

    Attributes:
        urls: List of URLs to extract (1-20, each ≤ 2048 chars).
        format: Content format (``"text"`` / ``"markdown"``, default markdown).
        max_age_seconds: Cache window in seconds (non-negative). The server
            enforces a minimum of 300s (5 min); a URL whose cached version is
            older is re-fetched. Out-of-range values are adjusted server-side.
            Defaults to 86400s (24h) server-side.
        query: Optional query for highlight extraction (max 500 chars).
        timeout: Per-URL upstream fetch timeout in seconds (1-60, default 30).
        include_images: Return image objects, and ``cover_image`` when the page
            has one (default False).
        include_videos: Return video objects (default False).
        include_audio: Return audio objects (default False).
        mode: Extraction mode, ``"standard"`` / ``"advanced"`` / ``"auto"``.
            ``None`` omits the field and the server uses ``"standard"``; the
            SDK never injects a default.

            - ``"standard"`` (default when omitted): fastest and cheapest.
              Right for well-structured pages without anti-bot protection:
              news, blogs, docs, product pages, static sites. On login-walled,
              JS-heavy or anti-bot sites it may return empty content or only a
              page skeleton and still report ``status="success"``.
            - ``"advanced"``: highest success rate. Renders in a real browser
              with stronger anti-bot handling; slower and 2.5x the price. Use
              it for known hard sites: anti-bot/WAF-protected sites, JS-heavy
              SPAs, social sites (Reddit, X, LinkedIn), academic sites
              (ResearchGate), dynamically loaded content.
            - ``"auto"``: picks per URL, using standard where it suffices and
              escalating to advanced only for hard URLs; each URL is billed at
              the mode it actually used. Use it for a mixed batch when you
              can't tell which URLs are hard. If most URLs are hard sites, its
              cost approaches all-advanced.

            Rule of thumb: ordinary sites → standard (or omit); known hard
            sites → advanced; mixed or unsure → auto. Recovery: if a standard
            result failed or came back empty/skeletal
            (``page_structure.primary == "No Main Content"``, or very short
            content on a page that should have a body), retry just those URLs
            with ``"advanced"``. With advanced/auto, raise ``timeout`` (e.g.
            60). Per-URL ``resolved_mode`` shows the mode each URL used;
            billing is ``ExtractResponse.successful_by_mode``.
        include_links: Return the page's links (``ExtractItem.links``). Accepts
            an :class:`ExtractLinksOptions` or a plain dict; ``{}`` uses the
            server defaults (``prefer_internal``, 200 links).
        include_html: Return each successful page's HTML
            (``ExtractItem.html``). Accepts an :class:`ExtractHTMLOptions` or
            a plain dict; ``{}`` means ``{"type": "raw"}``. Up to 10 MiB per
            URL and 50 MiB per request; see ``ExtractItem.html``.
        include_brand: Return the brand information detected on each
            successful page (``ExtractItem.brand``). Accepts an
            :class:`ExtractBrandOptions` or ``{}``. Detection can take longer,
            so raise ``timeout`` accordingly.
    """

    urls: List[str] = Field(
        ...,
        min_length=1,
        max_length=EXTRACT_MAX_URLS,
        description="URLs to extract (1-20)",
    )
    format: Optional[str] = Field(
        None,
        description="Format: text/markdown (default markdown)",
    )
    max_age_seconds: Optional[int] = Field(
        None,
        ge=0,
        description=(
            f"Cache window in seconds (server minimum "
            f"{EXTRACT_MIN_CACHE_WINDOW_SECONDS}); out-of-range values are "
            f"adjusted server-side, default {EXTRACT_DEFAULT_CACHE_WINDOW_SECONDS}"
        ),
    )
    query: Optional[str] = Field(
        None,
        max_length=EXTRACT_MAX_QUERY_LENGTH,
        description="Query for highlight extraction",
    )
    timeout: Optional[int] = Field(
        None,
        ge=EXTRACT_MIN_TIMEOUT,
        le=EXTRACT_MAX_TIMEOUT,
        description=(
            f"Upstream timeout in seconds "
            f"({EXTRACT_MIN_TIMEOUT}-{EXTRACT_MAX_TIMEOUT}, "
            f"default {EXTRACT_DEFAULT_TIMEOUT})"
        ),
    )
    include_images: Optional[bool] = Field(
        None,
        description="Return image objects (also returns cover_image when present)",
    )
    include_videos: Optional[bool] = Field(
        None,
        description="Return video objects",
    )
    include_audio: Optional[bool] = Field(
        None,
        description="Return audio objects",
    )
    mode: Optional[str] = Field(
        None,
        description="Extraction mode: standard/advanced/auto (server default standard)",
    )
    include_links: Optional[ExtractLinksOptions] = Field(
        None,
        description="Return page links; {} uses the server defaults",
    )
    include_html: Optional[ExtractHTMLOptions] = Field(
        None,
        description="Return each page's HTML; {} means type raw",
    )
    include_brand: Optional[ExtractBrandOptions] = Field(
        None,
        description="Return the brand information detected on each page; takes {}",
    )

    @field_validator("urls")
    @classmethod
    def validate_urls(cls, v: List[str]) -> List[str]:
        """Validate each URL is non-empty and ≤ 2048 chars."""
        for i, url in enumerate(v):
            if not url:
                raise ValueError(f"urls[{i}] must not be empty")
            if len(url) > EXTRACT_MAX_URL_LENGTH:
                raise ValueError(
                    f"urls[{i}] exceeds max length {EXTRACT_MAX_URL_LENGTH}"
                )
        return v

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: Optional[str]) -> Optional[str]:
        """Validate format."""
        if v is not None and v not in FORMAT_OPTIONS:
            raise ValueError(f"format must be one of {FORMAT_OPTIONS}")
        return v

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: Optional[str]) -> Optional[str]:
        """Validate mode."""
        if v is not None and v not in EXTRACT_MODE_OPTIONS:
            raise ValueError(f"mode must be one of {EXTRACT_MODE_OPTIONS}")
        return v


class ExtractCategory(OctenBaseModel):
    """Page classification produced by the classifier when enabled.

    Attributes:
        primary: Primary category label
        secondary: Secondary category label
    """

    primary: Optional[str] = Field(None, description="Primary category")
    secondary: Optional[str] = Field(None, description="Secondary category")


class ExtractPageStructure(OctenBaseModel):
    """Page structure classification produced by the classifier when enabled.

    Attributes:
        primary: Primary structure label
        secondary: Secondary structure label
    """

    primary: Optional[str] = Field(None, description="Primary structure")
    secondary: Optional[str] = Field(None, description="Secondary structure")


class ExtractCoverImage(OctenBaseModel):
    """Page cover image.

    Returned only when ``include_images=True`` and the page has a cover image.

    Attributes:
        url: Cover image URL.
    """

    url: Optional[str] = Field(None, description="Cover image URL")


class ExtractLink(OctenBaseModel):
    """One link found on the page (when ``include_links`` is set).

    Attributes:
        url: Link target URL.
        anchor_text: The link's anchor text.
        is_external: Whether the link points to another registered domain.
    """

    url: Optional[str] = Field(None, description="Link URL")
    anchor_text: Optional[str] = Field(None, description="Anchor text")
    is_external: Optional[bool] = Field(
        None, description="Whether the link points to another registered domain"
    )


class ExtractHTML(OctenBaseModel):
    """A page's HTML (when ``include_html`` is set).

    Attributes:
        content: The page's HTML of the requested ``type`` (may not exactly
            match the source you download yourself), cut from the end at
            10 MiB.
    """

    content: Optional[str] = Field(None, description="Page HTML")


class ExtractBrandLogo(OctenBaseModel):
    """The primary logo.

    Attributes:
        url: Logo URL; a data URI when the logo is an inline SVG.
    """

    url: Optional[str] = Field(None, description="Logo URL")


class ExtractBrandColors(OctenBaseModel):
    """Brand colors as uppercase hex codes (``#RRGGBB``).

    Each is ``None`` when it cannot be determined.

    Attributes:
        primary: Primary brand color.
        secondary: Secondary brand color.
        accent: Accent color for buttons and highlights.
        background: Main page background color.
        text: Body text color.
        link: Link color.
    """

    primary: Optional[str] = Field(None, description="Primary brand color")
    secondary: Optional[str] = Field(None, description="Secondary brand color")
    accent: Optional[str] = Field(None, description="Accent color")
    background: Optional[str] = Field(None, description="Main page background color")
    text: Optional[str] = Field(None, description="Body text color")
    link: Optional[str] = Field(None, description="Link color")


class ExtractBrandFont(OctenBaseModel):
    """A font used on the page.

    Attributes:
        family: Font family name.
        role: ``"heading"``, ``"body"`` or ``"code"``; ``None`` when it cannot
            be determined.
    """

    family: Optional[str] = Field(None, description="Font family name")
    role: Optional[str] = Field(None, description="Where the font is used: heading/body/code")


class ExtractBrandConfidence(OctenBaseModel):
    """Detection confidence.

    Attributes:
        overall: ``"high"``, ``"medium"`` or ``"low"``.
    """

    overall: Optional[str] = Field(None, description="Overall confidence: high/medium/low")


class ExtractBrand(OctenBaseModel):
    """Brand information detected on a page (when ``include_brand`` is set).

    ``name``, ``color_scheme`` and ``logo`` can be ``None`` on their own.

    Attributes:
        name: Brand name.
        color_scheme: The page's color scheme, ``"light"`` or ``"dark"``.
        logo: The primary logo.
        colors: Brand colors.
        fonts: Fonts used on the page; empty when none are detected.
        confidence: Detection confidence.
    """

    name: Optional[str] = Field(None, description="Brand name")
    color_scheme: Optional[str] = Field(None, description="Color scheme: light/dark")
    logo: Optional[ExtractBrandLogo] = Field(None, description="The primary logo")
    colors: Optional[ExtractBrandColors] = Field(None, description="Brand colors")
    fonts: Optional[List[ExtractBrandFont]] = Field(None, description="Fonts used on the page")
    confidence: Optional[ExtractBrandConfidence] = Field(None, description="Detection confidence")


class ExtractItem(OctenBaseModel):
    """One URL's extract result.

    Attributes:
        url: The requested URL.
        status: ``"success"`` or ``"failed"``.
        title: Page title.
        full_content: Extracted page content.
        highlights: Query-driven highlight snippets (when ``query`` set).
        time_published: Page published time (ISO 8601).
        time_last_crawled: Last crawl time (ISO 8601).
        error_message: Failure reason; populated only when ``status="failed"``.
            Note: the server intentionally does NOT expose ``error_code`` on the
            public response — failure reason is communicated via this string.
        favicon: Favicon URL. Returned by default when available.
        cover_image: Page cover image ``{url}`` (when ``include_images=True``
            and the page has a cover image).
        images: Image objects, each ``{url}`` (when ``include_images=True``).
            Kept as raw dicts (``List[Any]``) so unknown fields survive.
        videos: Video objects, each ``{url}`` (when ``include_videos=True``).
        audio: Audio objects, each ``{url}`` (when ``include_audio=True``). Note: the
            public wire key is ``audio`` (singular), although upstream sources
            use ``audios``.
        resolved_mode: The mode actually used for this URL. Known values are
            ``"standard"`` and ``"advanced"``; typed as ``str`` so a new server
            value does not break parsing. Always present when
            ``status="success"``, absent when failed. It may differ from the requested ``mode``: ``auto``
            picks per URL, and an ``advanced`` request can resolve to
            ``standard``.
        links: Links found on the page (when ``include_links`` is set and
            links were found).
        html: The page's HTML (when ``include_html`` is set, the URL
            succeeded and HTML is available). Otherwise ``None``, with the
            reason in ``ExtractResponse.warning``. A request returns at most
            50 MiB of HTML; later URLs come back without it.
        brand: The brand information detected on the page (when
            ``include_brand`` is set and the URL succeeded). ``None`` when no
            brand is detected; ``ExtractResponse.warning`` then names the URL.
        category: Page classification (when classifier enabled server-side).
        page_structure: Page structure (when classifier enabled server-side).
    """

    url: str = Field(..., description="URL")
    status: Literal["success", "failed"] = Field(
        ..., description="Extraction status"
    )
    title: Optional[str] = Field(None, description="Page title")
    full_content: Optional[str] = Field(None, description="Page content")
    highlights: Optional[List[str]] = Field(None, description="Highlight snippets")
    time_published: Optional[str] = Field(None, description="Published time")
    time_last_crawled: Optional[str] = Field(None, description="Last crawl time")
    error_message: Optional[str] = Field(None, description="Failure reason")
    favicon: Optional[str] = Field(None, description="Favicon URL")
    cover_image: Optional[ExtractCoverImage] = Field(
        None, description="Page cover image"
    )
    images: Optional[List[Any]] = Field(None, description="Image objects")
    videos: Optional[List[Any]] = Field(None, description="Video objects")
    audio: Optional[List[Any]] = Field(None, description="Audio objects")
    resolved_mode: Optional[str] = Field(
        None, description="Mode actually used for this URL: standard/advanced"
    )
    links: Optional[List[ExtractLink]] = Field(None, description="Page links")
    html: Optional[ExtractHTML] = Field(None, description="Page HTML")
    brand: Optional[ExtractBrand] = Field(None, description="Page brand information")
    category: Optional[ExtractCategory] = Field(None, description="Page category")
    page_structure: Optional[ExtractPageStructure] = Field(
        None, description="Page structure"
    )


class ExtractResponse(OctenBaseModel):
    """Extract API response model.

    Attributes:
        code: Response code (0 for success).
        msg: Response message.
        data: Response data (contains ``results``).
        meta: Metadata (usage, latency, warning).
        request_id: Server-assigned request id; if the caller sent an
            ``X-Request-Id`` header the server echoes that value here.
    """

    code: int = Field(..., description="Response code")
    msg: str = Field(..., description="Response message")
    data: Dict[str, Any] = Field(..., description="Response data")
    meta: Dict[str, Any] = Field(..., description="Metadata")
    request_id: Optional[str] = Field(None, description="Request id")

    @property
    def results(self) -> List[Dict[str, Any]]:
        """List of per-URL extract results as raw dicts."""
        results = self.data.get("results")
        return results if isinstance(results, list) else []

    @property
    def items(self) -> List[ExtractItem]:
        """Per-URL results parsed into ``ExtractItem`` models.

        Raises:
            OctenAPIError: when any row in ``data.results`` fails to parse
                as an ``ExtractItem`` (likely a server contract drift).
                The error message identifies the offending row index;
                ``self.results`` remains accessible as the raw-dict escape
                hatch so callers can recover the surviving payload.
        """
        parsed: List[ExtractItem] = []
        for i, r in enumerate(self.results):
            if not isinstance(r, dict):
                continue
            try:
                parsed.append(ExtractItem(**r))
            except Exception as e:
                raise OctenAPIError(
                    f"results[{i}] malformed: {e}. "
                    f"Inspect .results for the raw payload."
                ) from e
        return parsed

    @property
    def usage(self) -> Optional[Dict[str, Any]]:
        """Per-request usage (``total_urls`` / ``successful_urls`` /
        ``successful_by_mode``)."""
        raw = self.meta.get("usage")
        return raw if isinstance(raw, dict) else None

    @property
    def total_urls(self) -> Optional[int]:
        """Total URLs in the request."""
        usage = self.usage
        if usage is None:
            return None
        v = usage.get("total_urls")
        return v if isinstance(v, int) else None

    @property
    def successful_urls(self) -> Optional[int]:
        """Number of URLs with ``status="success"`` in this batch."""
        usage = self.usage
        if usage is None:
            return None
        v = usage.get("successful_urls")
        return v if isinstance(v, int) else None

    @property
    def successful_by_mode(self) -> Optional[Dict[str, Any]]:
        """Successful URLs per mode (``standard_urls`` / ``advanced_urls``).

        Billing is authoritative from this field, not from summing each
        item's ``resolved_mode``. Failed URLs are not billed.
        """
        usage = self.usage
        if usage is None:
            return None
        v = usage.get("successful_by_mode")
        return v if isinstance(v, dict) else None

    def _by_mode_count(self, key: str) -> Optional[int]:
        by_mode = self.successful_by_mode
        if by_mode is None:
            return None
        v = by_mode.get(key)
        return v if isinstance(v, int) else None

    @property
    def standard_urls(self) -> Optional[int]:
        """Successful URLs billed at the standard rate."""
        return self._by_mode_count("standard_urls")

    @property
    def advanced_urls(self) -> Optional[int]:
        """Successful URLs billed at the advanced rate."""
        return self._by_mode_count("advanced_urls")

    @property
    def latency(self) -> Optional[int]:
        """End-to-end server latency in milliseconds."""
        v = self.meta.get("latency")
        return v if isinstance(v, int) else None

    @property
    def warning(self) -> Optional[str]:
        """Non-fatal warning attached by the server."""
        v = self.meta.get("warning")
        return v if isinstance(v, str) else None
