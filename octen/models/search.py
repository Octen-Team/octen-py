"""Search API data models"""

from typing import Optional, List, Dict, Any, Annotated
from pydantic import Field, StringConstraints, field_validator
from .base import OctenBaseModel
from ..utils.constants import (
    TOPIC_OPTIONS,
    TIME_BASIS_OPTIONS,
    TIME_RANGE_OPTIONS,
    FORMAT_OPTIONS,
    SAFESEARCH_OPTIONS,
)


# Domain / text filter entries are capped at 30 characters each by the API.
_FilterStr = Annotated[str, StringConstraints(max_length=30)]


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


class SearchRequest(OctenBaseModel):
    """Search API request model

    Attributes:
        query: Search queryString
        topic: Search category (general/news)
        count: Number of results
        include_domains: List of included domains
        exclude_domains: List of excluded domains
        include_text: List of text that must be included
        exclude_text: List of text that must be excluded
        time_basis: Time basis (auto/published/crawled)
        time_range: Relative time window (day/week/month/year or d/w/m/y)
        start_time: Start time (ISO 8601 format)
        end_time: End time (ISO 8601 format)
        highlight: Highlight options
        format: Content format (text/markdown)
        safesearch: Safesearch level (off/strict)
        full_content: Full content options
        include_images: Whether to include images in results
        include_videos: Whether to include videos in results
    """

    query: str = Field(
        ...,
        max_length=500,
        description="Search query",
    )
    topic: Optional[str] = Field(
        "general",
        description="Search category: general/news",
    )
    count: Optional[int] = Field(
        5,
        ge=1,
        le=100,
        description="Number of results",
    )
    include_domains: Optional[List[_FilterStr]] = Field(
        None,
        max_length=1000,
        description="Include domains (max 1000, each ≤30 chars)",
    )
    exclude_domains: Optional[List[_FilterStr]] = Field(
        None,
        max_length=150,
        description="Exclude domains (max 150, each ≤30 chars)",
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
    format: Optional[str] = Field(
        "text",
        description="Format: text/markdown",
    )
    safesearch: Optional[str] = Field(
        "strict",
        description="Safesearch: off/strict",
    )
    full_content: Optional[FullContentOptions] = Field(
        None,
        description="Full content options",
    )
    include_images: Optional[bool] = Field(
        False,
        description="Whether to include images in results",
    )
    include_videos: Optional[bool] = Field(
        False,
        description="Whether to include videos in results",
    )

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, v: Optional[str]) -> Optional[str]:
        """Validate topic"""
        if v is not None and v not in TOPIC_OPTIONS:
            raise ValueError(f"topic must be one of {TOPIC_OPTIONS}")
        return v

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
        videos: Video URLs found on the page (when include_videos is true)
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
