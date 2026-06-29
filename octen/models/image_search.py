"""Image Search API data models (invite-only beta)"""

from typing import Optional, List, Dict, Any
from pydantic import Field, field_validator
from .base import OctenBaseModel
from ..utils.constants import (
    IMAGE_SEARCH_MAX_COUNT,
    IMAGE_TOPIC_OPTIONS,
    TIME_RANGE_OPTIONS,
    SAFESEARCH_OPTIONS,
)


class HtmlSnippetOptions(OctenBaseModel):
    """HTML snippet options for image search results.

    Attributes:
        enable: Whether to return an ``html_snippet`` for each result.
        max_tokens: Maximum token count for the rendered HTML snippet.
    """

    enable: bool = Field(False, description="Whether to return HTML snippet")
    max_tokens: int = Field(
        5000,
        ge=1,
        description="Max tokens for HTML snippet",
    )


class ImageSearchInput(OctenBaseModel):
    """A single image-search input item.

    Attributes:
        type: ``"text"`` or ``"image"``.
        url: Public URL (used for ``type="image"``).
        data: Inline text payload (used for ``type="text"``).
    """

    type: str = Field(..., description="Input type: text/image")
    url: Optional[str] = Field(None, description="Public image URL")
    data: Optional[str] = Field(None, description="Text payload")


class ImageSearchRequest(OctenBaseModel):
    """Image Search API request model.

    Attributes:
        inputs: List of text/image inputs (at least one required).
        topic: Search category (general/design, default general).
        count: Number of results (1-10, default 5).
        include_domains: List of included domains.
        exclude_domains: List of excluded domains.
        time_range: Relative time window (day/week/month/year or d/w/m/y).
        start_time: Start time (ISO 8601 format).
        end_time: End time (ISO 8601 format).
        safesearch: Safesearch level (off/strict, default strict).
        html_snippet: HTML snippet options.
    """

    inputs: List[ImageSearchInput] = Field(
        ...,
        min_length=1,
        description="Text/image inputs (at least one)",
    )
    topic: Optional[str] = Field(
        "general",
        description="Search category: general/design",
    )
    count: Optional[int] = Field(
        5,
        ge=1,
        le=IMAGE_SEARCH_MAX_COUNT,
        description="Number of results (1-10)",
    )
    include_domains: Optional[List[str]] = Field(
        None,
        description="Include domains",
    )
    exclude_domains: Optional[List[str]] = Field(
        None,
        description="Exclude domains",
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
    safesearch: Optional[str] = Field(
        "strict",
        description="Safesearch: off/strict",
    )
    html_snippet: Optional[HtmlSnippetOptions] = Field(
        None,
        description="HTML snippet options",
    )

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, v: Optional[str]) -> Optional[str]:
        """Validate topic"""
        if v is not None and v not in IMAGE_TOPIC_OPTIONS:
            raise ValueError(f"topic must be one of {IMAGE_TOPIC_OPTIONS}")
        return v

    @field_validator("time_range")
    @classmethod
    def validate_time_range(cls, v: Optional[str]) -> Optional[str]:
        """Validate time range"""
        if v is not None and v not in TIME_RANGE_OPTIONS:
            raise ValueError(f"time_range must be one of {TIME_RANGE_OPTIONS}")
        return v

    @field_validator("safesearch")
    @classmethod
    def validate_safesearch(cls, v: Optional[str]) -> Optional[str]:
        """Validate safesearch"""
        if v is not None and v not in SAFESEARCH_OPTIONS:
            raise ValueError(f"safesearch must be one of {SAFESEARCH_OPTIONS}")
        return v


class ImageSearchResponse(OctenBaseModel):
    """Image Search API response model.

    The live success envelope may OMIT ``code``/``msg``, so both are optional.

    Attributes:
        code: Response code (0 for success); may be absent.
        msg: Response message; may be absent.
        data: Response data (contains ``results``).
        meta: Metadata (usage, latency, warning); may be absent.
    """

    code: Optional[int] = Field(None, description="Response code")
    msg: Optional[str] = Field(None, description="Response message")
    data: Dict[str, Any] = Field(..., description="Response data")
    meta: Optional[Dict[str, Any]] = Field(None, description="Metadata")

    @property
    def results(self) -> List[Dict[str, Any]]:
        """List of image-search results."""
        return self.data.get("results", [])

    @property
    def usage(self) -> Optional[Dict[str, Any]]:
        """Per-request usage information."""
        if self.meta is None:
            return None
        return self.meta.get("usage")

    @property
    def latency(self) -> Optional[Any]:
        """End-to-end server latency."""
        if self.meta is None:
            return None
        return self.meta.get("latency")

    @property
    def warning(self) -> Optional[str]:
        """Non-fatal warning attached by the server."""
        if self.meta is None:
            return None
        return self.meta.get("warning")
