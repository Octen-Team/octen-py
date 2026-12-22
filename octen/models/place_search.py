"""Place Search API data models.

Not built on the search-family models: ``/place-search`` nests its web filters
under ``web_search``, defaults them off, and takes a location. Reusing
CommonSearchOptions would have produced a flat shape the endpoint rejects.
"""

# `Annotated` landed in typing on 3.9; this package still declares 3.8.
# typing_extensions re-exports it and is already a hard dependency of
# pydantic, so importing it from there costs nothing and keeps the
# floor we advertise actually importable.
from typing import Optional, List, Dict, Any
from typing_extensions import Annotated
from pydantic import Field, StringConstraints, field_validator, model_validator

from .base import OctenBaseModel, OctenRequestModel
from .search import HighlightOptions, FullContentOptions, UserLocation  # UserLocation is re-exported
from ..utils.constants import (
    PLACES_MODE_OPTIONS,
    PLACES_SORT_OPTIONS,
    TIME_BASIS_OPTIONS,
    TIME_RANGE_OPTIONS,
)

# Restated rather than importing search's private copy, as `chat` does.
_DomainStr = Annotated[str, StringConstraints(max_length=60)]


class PlacesOptions(OctenRequestModel):
    """Controls the place cards.

    Attributes:
        count: Places to return (1-20)
        mode: Processing mode, "standard" (server default) or "lite"
        sort: "relevance" (server default) or "distance", nearest first;
            "distance" needs ``latitude`` and ``longitude`` on the request
    """

    count: Optional[int] = Field(None, ge=1, le=20, description="Places to return")
    mode: Optional[str] = Field(None, description="Processing mode: standard/lite")
    sort: Optional[str] = Field(
        None, description="Order: relevance/distance; distance needs coordinates"
    )

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: Optional[str]) -> Optional[str]:
        """Validate mode"""
        if v is not None and v not in PLACES_MODE_OPTIONS:
            raise ValueError(f"mode must be one of {PLACES_MODE_OPTIONS}")
        return v

    @field_validator("sort")
    @classmethod
    def validate_sort(cls, v: Optional[str]) -> Optional[str]:
        """Validate sort"""
        if v is not None and v not in PLACES_SORT_OPTIONS:
            raise ValueError(f"sort must be one of {PLACES_SORT_OPTIONS}")
        return v


class PlaceWebSearchOptions(OctenRequestModel):
    """Web results alongside the places.

    Off unless asked for: the places are the answer and the pages cost
    context, which is the inverse of the other search endpoints. These are the
    filters the search family spreads beside ``query``; here they nest.

    Attributes:
        enable: Whether to return web results (server default: off)
        count: Web results (1-100)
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
    full_content: Optional[FullContentOptions] = Field(
        None, description="Full content options"
    )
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


class PlaceSearchRequest(OctenRequestModel):
    """Place Search API request model.

    Attributes:
        query: What to look for (max 500 chars)
        latitude: WGS84 latitude to search around; needs ``longitude``
        longitude: WGS84 longitude to search around; needs ``latitude``
        radius: Metres around the point (1-50000); needs both coordinates
        user_location: Approximate location, when coordinates are unknown
        places: How many places to return, their processing mode and their order
        web_search: Web results alongside the places (off by default)
    """

    query: str = Field(..., max_length=500, description="What to look for")
    latitude: Optional[float] = Field(
        None, ge=-90, le=90, description="WGS84 latitude; needs longitude"
    )
    longitude: Optional[float] = Field(
        None, ge=-180, le=180, description="WGS84 longitude; needs latitude"
    )
    radius: Optional[int] = Field(
        None, ge=1, le=50000, description="Metres around the point; needs coordinates"
    )
    user_location: Optional[UserLocation] = Field(
        None, description="Approximate location, when coordinates are unknown"
    )
    places: Optional[PlacesOptions] = Field(None, description="Controls the place cards")
    web_search: Optional[PlaceWebSearchOptions] = Field(
        None, description="Web results alongside the places"
    )

    @model_validator(mode="after")
    def validate_location(self) -> "PlaceSearchRequest":
        """Reject a location the API would answer with a 400.

        Half a coordinate pair is not a point, and a radius and a distance
        measure from one. Catching these here costs a round trip less and
        names the missing half, which the status code cannot.
        """
        has_lat = self.latitude is not None
        has_lon = self.longitude is not None
        if has_lat != has_lon:
            missing = "longitude" if has_lat else "latitude"
            raise ValueError(f"{missing} is required when the other is given — a point needs both")
        if self.radius is not None and not has_lat:
            raise ValueError("radius needs latitude and longitude — it measures from that point")
        if self.places is not None and self.places.sort == "distance" and not has_lat:
            raise ValueError(
                'places.sort "distance" needs latitude and longitude — it measures from that point'
            )
        return self


class PlaceSearchResponse(OctenBaseModel):
    """Place Search API response model.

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
    def places(self) -> List[Dict[str, Any]]:
        """The place cards. Fields that could not be resolved are omitted."""
        return self.data.get("places", [])

    @property
    def results(self) -> List[Dict[str, Any]]:
        """Web results — empty unless ``web_search.enable`` was true."""
        return self.data.get("results", [])

    @property
    def location(self) -> Optional[Dict[str, Any]]:
        """The point the search ran against, when one was given."""
        return self.data.get("location")

    @property
    def query(self) -> Optional[str]:
        """The query as the API received it."""
        return self.data.get("query")

    @property
    def usage(self) -> Optional[Dict[str, Any]]:
        """Usage information"""
        return self.meta.get("usage")

    @property
    def latency(self) -> Optional[Any]:
        """Latency in milliseconds"""
        return self.meta.get("latency")

    @property
    def warning(self) -> Optional[str]:
        """Any warning the API attached to the response"""
        return self.meta.get("warning")
