"""Test Place Search.

Not a search variant, and these pin the three ways it differs: the web filters
nest under ``web_search`` instead of sitting beside ``query``, web results are
off unless asked for, and it takes a location that the API answers with a 400
when it is half-given.
"""

import pytest
from pydantic import ValidationError
from unittest.mock import AsyncMock, MagicMock

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.http_client import HTTPClient
from octen.core.exceptions import OctenValidationError
from octen.models.place_search import (
    PlaceSearchRequest,
    PlaceSearchResponse,
    UserLocation,
)

PLACE_RESPONSE = {
    "code": 0,
    "msg": "success",
    "data": {
        "query": "coffee shops",
        "location": {"latitude": 35.6812, "longitude": 139.7671},
        "places": [{"name": "Kagari", "address": "Ginza", "distance": 1240}],
    },
    "meta": {"usage": {"num_search_queries": 1}, "latency": 820},
}


# ---- the location contract ---------------------------------------------------

@pytest.mark.parametrize("bad,names", [
    ({"query": "q", "latitude": 35.6}, "longitude"),
    ({"query": "q", "longitude": 139.7}, "latitude"),
    ({"query": "q", "radius": 500}, "radius"),
    ({"query": "q", "latitude": 35.6, "radius": 500}, "longitude"),
])
def test_half_a_location_is_refused_and_says_which_half(bad, names):
    """The API answers these with a 400; the status code cannot name the gap."""
    with pytest.raises(Exception) as exc:
        PlaceSearchRequest(**bad)
    assert names in str(exc.value)


def test_a_full_pair_with_a_radius_is_accepted():
    r = PlaceSearchRequest(query="q", latitude=35.6, longitude=139.7, radius=500)
    assert r.model_dump(exclude_none=True, mode="json") == {
        "query": "q", "latitude": 35.6, "longitude": 139.7, "radius": 500,
    }


# docs.octen.ai/api-reference/place-search: "`distance` requires `latitude` and `longitude`."
@pytest.mark.parametrize("extra", [
    {},
    {"user_location": {"type": "approximate", "city": "Tokyo", "country": "JP"}},
])
def test_sort_by_distance_needs_coordinates(extra):
    with pytest.raises(ValidationError) as exc:
        PlaceSearchRequest(query="q", places={"sort": "distance"}, **extra)
    assert "places.sort" in str(exc.value)
    assert "latitude and longitude" in str(exc.value)


@pytest.mark.parametrize("places", [
    {"count": 2}, {"mode": "standard"}, {"mode": "lite"}, {"sort": "relevance"},
])
def test_other_places_options_need_no_coordinates(places):
    assert PlaceSearchRequest(query="q", places=places).places is not None


def test_neither_coordinates_nor_radius_is_fine():
    """A query that names its own area needs no location at all."""
    r = PlaceSearchRequest(query="ramen in Shinjuku")
    assert r.model_dump(exclude_none=True, mode="json") == {"query": "ramen in Shinjuku"}


@pytest.mark.parametrize("bad", [
    {"latitude": 91}, {"latitude": -91}, {"longitude": 181}, {"longitude": -181},
    {"latitude": 1, "longitude": 1, "radius": 0},
    {"latitude": 1, "longitude": 1, "radius": 50001},
])
def test_bounds_match_the_reference(bad):
    with pytest.raises(Exception):
        PlaceSearchRequest(query="q", **bad)


def test_user_location_type_is_constrained():
    UserLocation(type="approximate", city="Lisbon")       # fine
    with pytest.raises(Exception):
        UserLocation(type="exact", city="Lisbon")


# ---- responses ---------------------------------------------------------------

def test_response_exposes_places_and_the_point():
    r = PlaceSearchResponse(**PLACE_RESPONSE)
    assert r.places[0]["name"] == "Kagari"
    assert r.location == {"latitude": 35.6812, "longitude": 139.7671}
    assert r.query == "coffee shops"


def test_web_results_read_as_empty_when_not_requested():
    """`web_search` is off by default, so `results` is normally absent."""
    r = PlaceSearchResponse(**PLACE_RESPONSE)
    assert r.results == []


# ---- the body actually sent --------------------------------------------------

@pytest.fixture
def sync_pair():
    http = MagicMock(spec=HTTPClient)
    c = Octen(api_key="test-key")
    c._http_client = http
    c.place_search._client = http
    return c, http


@pytest.fixture
def async_pair():
    http = MagicMock(spec=AsyncHTTPClient)
    http.request = AsyncMock()
    c = AsyncOcten(api_key="test-key")
    c._http_client = http
    c.place_search._client = http
    return c, http


def body(http):
    return http.request.call_args.kwargs["json"]


def endpoint(http):
    return http.request.call_args.kwargs["endpoint"]


def test_goes_to_its_own_endpoint(sync_pair):
    c, http = sync_pair
    http.request.return_value = PLACE_RESPONSE

    r = c.place_search.search("coffee shops", latitude=35.6812, longitude=139.7671)

    assert endpoint(http) == "/place-search"
    assert body(http)["query"] == "coffee shops"
    assert r.places[0]["distance"] == 1240


def test_web_filters_nest_never_top_level(sync_pair):
    """The one thing this endpoint does differently from the search family."""
    c, http = sync_pair
    http.request.return_value = PLACE_RESPONSE

    c.place_search.search(
        "ramen",
        web_search={"enable": True, "count": 4, "language": ["ja"]},
    )

    sent = body(http)
    assert "count" not in sent, "count must not be top-level on /place-search"
    assert "language" not in sent
    assert sent["web_search"]["count"] == 4
    assert sent["web_search"]["language"] == ["ja"]


def test_blocks_are_omitted_when_unset(sync_pair):
    c, http = sync_pair
    http.request.return_value = PLACE_RESPONSE

    c.place_search.search("museums")

    # web_search is off at the API — the inverse of the other search endpoints
    # — so sending our own copy would pin a default we do not own.
    assert body(http) == {"query": "museums"}


def test_user_location_passes_through(sync_pair):
    c, http = sync_pair
    http.request.return_value = PLACE_RESPONSE

    c.place_search.search(
        "restaurants",
        user_location=UserLocation(type="approximate", city="Lisbon", country="PT"),
    )

    assert body(http)["user_location"] == {
        "type": "approximate", "city": "Lisbon", "country": "PT",
    }
    assert "latitude" not in body(http)


def test_resource_raises_octen_validation_error(sync_pair):
    """A bad location must arrive as the SDK's error, not a bare pydantic one."""
    c, http = sync_pair
    http.request.return_value = PLACE_RESPONSE

    with pytest.raises(OctenValidationError):
        c.place_search.search("q", latitude=35.6)
    http.request.assert_not_called()


@pytest.mark.asyncio
async def test_async_sends_the_same_body(sync_pair, async_pair):
    """The two clients must not drift; same call, same bytes on the wire."""
    sc, shttp = sync_pair
    ac, ahttp = async_pair
    shttp.request.return_value = PLACE_RESPONSE
    ahttp.request.return_value = PLACE_RESPONSE

    kwargs = dict(latitude=35.6812, longitude=139.7671, radius=1000,
                  places={"count": 3}, web_search={"enable": True})
    sc.place_search.search("coffee", **kwargs)
    await ac.place_search.search("coffee", **kwargs)

    assert body(shttp) == body(ahttp)
    assert endpoint(shttp) == endpoint(ahttp) == "/place-search"


def test_max_reviews_is_refused(sync_pair):
    """Not in the public API reference, so it is refused before anything is sent."""
    from octen.core.exceptions import OctenValidationError

    c, http = sync_pair
    with pytest.raises(OctenValidationError, match="max_reviews"):
        c.place_search.search("coffee", places={"count": 2, "max_reviews": 3})
    http.request.assert_not_called()


@pytest.mark.parametrize("places", [
    {"count": 2},
    {"mode": "standard"},
    {"mode": "lite"},
    {"sort": "relevance"},
    {"sort": "distance"},
    {"count": 20, "mode": "lite", "sort": "distance"},
])
def test_places_sends_only_what_is_set(sync_pair, places):
    c, http = sync_pair
    http.request.return_value = PLACE_RESPONSE

    c.place_search.search("coffee", latitude=35.6812, longitude=139.7671, places=places)

    assert body(http)["places"] == places


@pytest.mark.parametrize("places, field", [
    ({"mode": "turbo"}, "mode"),
    ({"mode": "LITE"}, "mode"),
    ({"sort": "nearest"}, "sort"),
])
def test_unknown_places_values_are_refused(sync_pair, places, field):
    c, http = sync_pair
    with pytest.raises(OctenValidationError, match=f"{field} must be one of"):
        c.place_search.search("coffee", latitude=35.6812, longitude=139.7671, places=places)
    http.request.assert_not_called()


# ---- the nested web_search validators ----------------------------------------

def test_nested_time_options_are_validated():
    from octen.models.place_search import PlaceWebSearchOptions

    PlaceWebSearchOptions(time_basis="published", time_range="week")  # fine
    with pytest.raises(Exception) as e:
        PlaceWebSearchOptions(time_basis="whenever")
    assert "time_basis" in str(e.value)
    with pytest.raises(Exception) as e:
        PlaceWebSearchOptions(time_range="fortnight")
    assert "time_range" in str(e.value)


def test_meta_accessors():
    r = PlaceSearchResponse(**PLACE_RESPONSE)
    assert r.usage == {"num_search_queries": 1}
    assert r.latency == 820
    assert r.warning is None
