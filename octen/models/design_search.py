"""Design Search API data models.

``/design-search`` returns design references as image results (screenshots of
web pages, page sections, app screens and slides, with their design values),
plus web results on the same query. Image and web options nest under
``images`` and ``web_search``; every option is left to the server default
unless set.
"""

# `Annotated` landed in typing on 3.9; this package still declares 3.8.
from typing import Any, Dict, List, Optional

from pydantic import Field, StringConstraints, field_validator, model_validator
from typing_extensions import Annotated

from ..utils.constants import TIME_BASIS_OPTIONS, TIME_RANGE_OPTIONS
from .base import OctenBaseModel, OctenRequestModel
from .search import FullContentOptions, HighlightOptions

# Restated rather than importing search's private copy, as place_search does.
_DomainStr = Annotated[str, StringConstraints(max_length=60)]


class DesignSnippetOptions(OctenRequestModel):
    """Reusable code for image results that have it.

    Attributes:
        enable: Whether to return ``snippet`` (server default: on)
        max_tokens: Max tokens of snippet code per result (100-100000;
            server default 5000)
    """

    enable: Optional[bool] = Field(None, description="Whether to return snippet")
    max_tokens: Optional[int] = Field(
        None, ge=100, le=100000, description="Max tokens of snippet code per result"
    )


class DesignImageOptions(OctenRequestModel):
    """What to return in ``data.images``.

    Attributes:
        enable: Whether to return image results (server default: on)
        count: Image results (1-100; server default 5)
        design_facts: Whether to return ``design_facts`` per image (server
            default: on)
        snippet: Snippet options
        group_id: Return the images of this group, in group order, instead of
            searching by ``query`` (it takes precedence when both are set).
            Takes the ``group.group_id`` of an image result.
    """

    enable: Optional[bool] = Field(None, description="Whether to return image results")
    count: Optional[int] = Field(None, ge=1, le=100, description="Image results")
    design_facts: Optional[bool] = Field(
        None, description="Whether to return design_facts per image"
    )
    snippet: Optional[DesignSnippetOptions] = Field(None, description="Snippet options")
    group_id: Optional[str] = Field(
        None,
        description=(
            "Return the images of this group, in group order; takes precedence "
            "over searching by query"
        ),
    )


class DesignWebSearchOptions(OctenRequestModel):
    """What to return in ``data.results``.

    These options apply to the web results only and do not affect the image
    results.

    Attributes:
        enable: Whether to return web results (server default: on)
        count: Web results (1-100; server default 5)
        highlight: Highlight options
        full_content: Full content options
        include_domains: Only return web results from these domains
        exclude_domains: Drop web results from these domains
        language: ISO 639-1 codes to filter web results by
        time_basis: Time basis (auto/published/crawled)
        time_range: Relative time window
        start_time: Start time (ISO 8601)
        end_time: End time (ISO 8601)
    """

    enable: Optional[bool] = Field(None, description="Whether to return web results")
    count: Optional[int] = Field(None, ge=1, le=100, description="Web results")
    highlight: Optional[HighlightOptions] = Field(None, description="Highlight options")
    full_content: Optional[FullContentOptions] = Field(None, description="Full content options")
    include_domains: Optional[List[_DomainStr]] = Field(
        None, max_length=1200, description="Include domains (max 1200, each ≤60 chars)"
    )
    exclude_domains: Optional[List[_DomainStr]] = Field(
        None, max_length=1200, description="Exclude domains (max 1200, each ≤60 chars)"
    )
    language: Optional[List[str]] = Field(
        None, description="ISO 639-1 codes to filter web results by"
    )
    time_basis: Optional[str] = Field(None, description="Time basis: auto/published/crawled")
    time_range: Optional[str] = Field(None, description="Relative time window")
    start_time: Optional[str] = Field(None, description="Start time ISO 8601")
    end_time: Optional[str] = Field(None, description="End time ISO 8601")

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


class DesignSearchRequest(OctenRequestModel):
    """Design Search API request model.

    Attributes:
        query: What to find design references for (max 500 chars). Optional
            when ``images.group_id`` is set.
        images: Image result options
        web_search: Web result options
    """

    query: Optional[str] = Field(None, max_length=500, description="The search query")
    images: Optional[DesignImageOptions] = Field(None, description="Image result options")
    web_search: Optional[DesignWebSearchOptions] = Field(None, description="Web result options")

    @model_validator(mode="after")
    def validate_query_or_group(self) -> "DesignSearchRequest":
        """Require a query unless a group is being fetched."""
        has_group = self.images is not None and bool(self.images.group_id)
        if not self.query and not has_group:
            raise ValueError("query is required unless images.group_id is set")
        return self


class DesignSearchResponse(OctenBaseModel):
    """Design Search API response model.

    Attributes:
        code: Response code (0 for success)
        msg: Response message
        request_id: Request id
        data: Response data: ``query``, ``images`` and ``results``
        meta: Metadata (usage, latency, warning)
    """

    code: int = Field(..., description="Response code")
    msg: str = Field(..., description="Response message")
    request_id: Optional[str] = Field(None, description="Request id")
    data: Dict[str, Any] = Field(..., description="Response data")
    meta: Dict[str, Any] = Field(..., description="Metadata")

    @property
    def query(self) -> Optional[str]:
        """The original query."""
        return self.data.get("query")

    @property
    def images(self) -> List[Dict[str, Any]]:
        """Image results: type, url, thumbnail, source_page, group,
        design_facts, snippet. Empty when ``images.enable`` was false."""
        return self.data.get("images") or []

    @property
    def results(self) -> List[Dict[str, Any]]:
        """Web results. Empty when ``web_search.enable`` was false."""
        return self.data.get("results") or []

    @property
    def usage(self) -> Optional[Dict[str, Any]]:
        """Usage information."""
        return self.meta.get("usage")

    @property
    def latency(self) -> Optional[Any]:
        """Response time in milliseconds."""
        return self.meta.get("latency")

    @property
    def warning(self) -> Optional[str]:
        """Warning message, if any."""
        return self.meta.get("warning")
