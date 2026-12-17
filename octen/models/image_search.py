"""Image Search API data models"""

from typing import Optional, List, Dict, Any
from pydantic import Field, field_validator
from .base import OctenBaseModel, OctenRequestModel
from .search import UserLocation
from ..utils.constants import (
    IMAGE_SEARCH_MAX_COUNT,
    SAFESEARCH_OPTIONS,
)


class ImageSearchInput(OctenRequestModel):
    """A single image-search input item.

    Attributes:
        type: ``"text"`` or ``"image"``.
        url: Public URL (used for ``type="image"``).
        data: Inline text payload (used for ``type="text"``).
    """

    type: str = Field(..., description="Input type: text/image")
    url: Optional[str] = Field(None, description="Public image URL")
    data: Optional[str] = Field(None, description="Text payload")


class ImageSearchRequest(OctenRequestModel):
    """Image Search API request model.

    Attributes:
        inputs: The single search input — one text input or one image input.
        count: Number of results (1-30, default 5).
        include_domains: List of included domains.
        exclude_domains: List of excluded domains.
        safesearch: Safesearch level (off/strict, default strict).
        user_location: The approximate location of the user.
    """

    inputs: List[ImageSearchInput] = Field(
        ...,
        min_length=1,
        max_length=1,
        description="Exactly one input: one text input or one image input",
    )
    count: Optional[int] = Field(
        5,
        ge=1,
        le=IMAGE_SEARCH_MAX_COUNT,
        description="Number of results (1-30)",
    )
    include_domains: Optional[List[str]] = Field(
        None,
        description="Include domains",
    )
    exclude_domains: Optional[List[str]] = Field(
        None,
        description="Exclude domains",
    )
    safesearch: Optional[str] = Field(
        "strict",
        description="Safesearch: off/strict",
    )
    user_location: Optional[UserLocation] = Field(
        None,
        description="The approximate location of the user.",
    )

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
