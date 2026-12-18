"""``user_location`` on Web Search, Web Search Premier, Broad Search and Image Search.

The API accepts it on /search, /search-premier, /broad-search (inside
``search_options``) and /image-search (checked against production on
2026-12-17), in the shape /place-search documents.
"""

import inspect
import json

import pytest
from pydantic import ValidationError

from octen import UserLocation
from tests.test_sync_async_bodies import _async_bodies, _sync_bodies

LOC = {
    "type": "approximate",
    "city": "San Francisco",
    "region": "California",
    "country": "US",
    "timezone": "America/Los_Angeles",
}

# name -> (call with the location, call without it, where the location sits in the body)
CASES = {
    "search": (
        lambda c: c.search.search("q", user_location=UserLocation(**LOC)),
        lambda c: c.search.search("q"),
        "/search",
        lambda b: b,
    ),
    "premier": (
        lambda c: c.search.search_premier("q", user_location=UserLocation(**LOC)),
        lambda c: c.search.search_premier("q"),
        "/search-premier",
        lambda b: b,
    ),
    "broad": (
        lambda c: c.search.broad_search("q", user_location=UserLocation(**LOC)),
        lambda c: c.search.broad_search("q"),
        "/broad-search",
        lambda b: b.get("search_options", {}),
    ),
    "image": (
        lambda c: c.image_search.search("q", user_location=UserLocation(**LOC)),
        lambda c: c.image_search.search("q"),
        "/image-search",
        lambda b: b,
    ),
}


@pytest.mark.parametrize("name", list(CASES))
def test_location_lands_where_the_endpoint_reads_it(name):
    call, _, path, where = CASES[name]
    sent = _sync_bodies(call)
    assert [(m, p) for m, p, _ in sent] == [("POST", path)]
    body = json.loads(sent[0][2])
    assert where(body)["user_location"] == LOC
    if name == "broad":
        assert "user_location" not in body


@pytest.mark.parametrize("name", list(CASES))
def test_async_sends_the_same_location_as_sync(name):
    call = CASES[name][0]
    sync_sent = _sync_bodies(call)
    assert _async_bodies(call) == sync_sent


@pytest.mark.parametrize("name", list(CASES))
def test_location_absent_when_unset(name):
    _, call, _, where = CASES[name]
    for sent in (_sync_bodies(call), _async_bodies(call)):
        body = json.loads(sent[0][2])
        assert "user_location" not in body
        assert "user_location" not in where(body)


def test_a_dict_is_accepted_and_sent_as_given():
    sent = _sync_bodies(lambda c: c.search.search("q", user_location={"country": "JP"}))
    assert json.loads(sent[0][2])["user_location"] == {"country": "JP"}


def test_type_other_than_approximate_is_refused_before_sending():
    with pytest.raises(ValidationError):
        UserLocation(type="exact")


def test_one_class_for_place_search_and_the_search_endpoints():
    from octen.models.place_search import UserLocation as PlaceUserLocation
    from octen.models.search import UserLocation as SearchUserLocation

    assert UserLocation is PlaceUserLocation is SearchUserLocation


@pytest.mark.parametrize(
    "path, name",
    [
        ("octen.resources.search.SearchResource", "search"),
        ("octen.resources.search.SearchResource", "search_premier"),
        ("octen.resources.search.SearchResource", "broad_search"),
        ("octen.resources.image_search.ImageSearchResource", "search"),
        ("octen.async_client.AsyncSearchResource", "search"),
        ("octen.async_client.AsyncSearchResource", "search_premier"),
        ("octen.async_client.AsyncSearchResource", "broad_search"),
        ("octen.async_client.AsyncImageSearchResource", "search"),
    ],
)
def test_user_location_is_keyword_only(path, name):
    import importlib

    mod, cls = path.rsplit(".", 1)
    param = inspect.signature(getattr(getattr(importlib.import_module(mod), cls), name)).parameters[
        "user_location"
    ]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    assert param.default is None


def test_not_opened_to_other_endpoints():
    from octen.models.design_search import DesignWebSearchOptions
    from octen.models.place_search import PlaceWebSearchOptions
    from octen.models.search import BusinessSearchRequest, NewsSearchRequest, PulseSearchRequest
    from octen.models.video_search import VideoSearchRequest

    for model in (
        PlaceWebSearchOptions,
        DesignWebSearchOptions,
        NewsSearchRequest,
        BusinessSearchRequest,
        PulseSearchRequest,
        VideoSearchRequest,
    ):
        assert "user_location" not in model.model_fields, model.__name__
