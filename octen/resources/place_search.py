"""Place Search API resource wrapper"""

from typing import Optional, List
from ..core.json_body import json_body
from .base import Resource
from ..models.place_search import (
    PlaceSearchRequest,
    PlaceSearchResponse,
    UserLocation,
    PlacesOptions,
    PlaceWebSearchOptions,
)
from ..utils.constants import ENDPOINT_PLACE_SEARCH


class PlaceSearchResource(Resource):
    """Place Search API resource

    Finds real-world places and returns each as a structured card.
    """

    def search(
        self,
        query: str,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        radius: Optional[int] = None,
        user_location: Optional[UserLocation] = None,
        places: Optional[PlacesOptions] = None,
        web_search: Optional[PlaceWebSearchOptions] = None,
        timeout: Optional[float] = None,
    ) -> PlaceSearchResponse:
        """Find real-world places.

        Each match comes back as a card: name, category, address, coordinates,
        phone, website, opening hours, status, rating and review count.
        Anything that could not be resolved is omitted, so check a field
        exists before quoting it.

        Pass ``latitude`` and ``longitude`` to search around a point -- every
        card then carries its ``distance`` in metres -- and ``radius`` to cap
        how far. When only the city is known, pass ``user_location`` instead;
        no distances come back that way. A query that names its own area
        ("ramen in Shinjuku") needs neither.

        Web pages about the places are opt-in via ``web_search``: the places
        are the answer here and the pages cost context, which is the inverse
        of the other search endpoints.

        Args:
            query: What to look for (max 500 chars)
            latitude: WGS84 latitude (-90 to 90). Must be sent with longitude
            longitude: WGS84 longitude (-180 to 180). Must be sent with latitude
            radius: Metres around the point (1-50000). Requires both coordinates
            user_location: Approximate location, when coordinates are unknown
            places: ``count`` (1-20), ``mode`` ("standard", the default, or
                "lite") and ``sort``: "relevance" (the default) or "distance",
                nearest first, which requires both coordinates
            web_search: Web results alongside the places; off by default
            timeout: Request timeout in seconds

        Returns:
            PlaceSearchResponse: place cards, and web results when asked for

        Raises:
            OctenValidationError: for half a coordinate pair, or a radius or
                ``sort="distance"`` without one -- all of which the API
                answers with a 400

        Example:
            >>> r = client.place_search.search(
            ...     "coffee shops", latitude=35.6812, longitude=139.7671, radius=1000
            ... )
            >>> for p in r.places:
            ...     print(p["name"], p.get("address"), p.get("distance"))
        """
        request = self._build_request(
            PlaceSearchRequest,
            "place_search",
            query=query,
            latitude=latitude,
            longitude=longitude,
            radius=radius,
            user_location=user_location,
            places=places,
            web_search=web_search,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_PLACE_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            PlaceSearchResponse, "place_search", response_data
        )
