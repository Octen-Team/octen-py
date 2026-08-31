"""Video Search API data models (invite-only beta)"""

from typing import Optional, List, Dict, Any
from pydantic import Field, field_validator
from .base import OctenBaseModel, OctenRequestModel
from ..utils.constants import (
    VIDEO_SEARCH_MAX_COUNT,
    TIME_RANGE_OPTIONS,
    SAFESEARCH_OPTIONS,
)


class VideoSearchInput(OctenBaseModel):
    """A single video-search input item (text only).

    Attributes:
        type: Always ``"text"`` for video search.
        data: Text payload (the query string).
    """

    type: str = Field("text", description="Input type (text only)")
    data: str = Field(..., description="Text payload")


class VideoMatchSegment(OctenBaseModel):
    """The matched segment within a video result.

    Attributes:
        start_seconds: Segment start offset in seconds.
        end_seconds: Segment end offset in seconds.
    """

    start_seconds: Optional[float] = Field(None, description="Segment start (s)")
    end_seconds: Optional[float] = Field(None, description="Segment end (s)")


class VideoSearchRequest(OctenRequestModel):
    """Video Search API request model.

    Attributes:
        inputs: List of text inputs (at least one required, text only).
        count: Number of results (1-10, default 5).
        time_range: Relative time window (day/week/month/year or d/w/m/y).
        start_time: Start time (ISO 8601 format).
        end_time: End time (ISO 8601 format).
        safesearch: Safesearch level (off/strict, default strict).
    """

    inputs: List[VideoSearchInput] = Field(
        ...,
        min_length=1,
        description="Text inputs (at least one)",
    )
    count: Optional[int] = Field(
        5,
        ge=1,
        le=VIDEO_SEARCH_MAX_COUNT,
        description="Number of results (1-10)",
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


class VideoSearchResponse(OctenBaseModel):
    """Video Search API response model.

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
        """List of video-search results."""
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
