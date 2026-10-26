"""Async search parity: same signature, same binding, same wire as sync."""

import inspect

import pytest
from unittest.mock import AsyncMock, MagicMock

from octen import AsyncOcten, Octen
from octen.async_client import AsyncSearchResource
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.http_client import HTTPClient
from octen.resources.search import SearchResource

SEARCH_RESPONSE = {"code": 0, "msg": "success", "data": {"results": []}, "meta": {}}
BROAD_RESPONSE = {
    "code": 0,
    "msg": "success",
    "data": {"queries": ["q"], "search_results": []},
    "meta": {},
}


@pytest.fixture
def sync_pair():
    http = MagicMock(spec=HTTPClient)
    c = Octen(api_key="test-key")
    c._http_client = http
    c.search._client = http
    return c, http


@pytest.fixture
def async_pair():
    http = MagicMock(spec=AsyncHTTPClient)
    http.request = AsyncMock()
    c = AsyncOcten(api_key="test-key")
    c._http_client = http
    c.search._client = http
    return c, http


def body(http):
    return http.request.call_args.kwargs["json"]


class TestSignatureParity:
    @pytest.mark.parametrize("name", ["search", "broad_search", "simple_search"])
    def test_async_signature_matches_sync(self, name):
        sync_sig = inspect.signature(getattr(SearchResource, name))
        async_sig = inspect.signature(getattr(AsyncSearchResource, name))

        assert list(async_sig.parameters) == list(sync_sig.parameters)
        for param, sync_param in sync_sig.parameters.items():
            assert async_sig.parameters[param].default == sync_param.default


class TestPositionalBinding:
    @pytest.mark.asyncio
    async def test_query_binds_positionally(self, async_pair):
        c, http = async_pair
        http.request.return_value = SEARCH_RESPONSE
        await c.search.search("q")
        assert body(http)["query"] == "q"

    @pytest.mark.asyncio
    async def test_second_positional_binds_to_topic(self, async_pair):
        c, http = async_pair
        http.request.return_value = SEARCH_RESPONSE
        await c.search.search("q", "news")
        assert body(http)["topic"] == "news"

    @pytest.mark.asyncio
    async def test_broad_search_second_positional_binds_to_max_queries(self, async_pair):
        c, http = async_pair
        http.request.return_value = BROAD_RESPONSE
        await c.search.broad_search("q", 3)
        assert body(http)["max_queries"] == 3

    @pytest.mark.asyncio
    async def test_same_wire_as_sync(self, sync_pair, async_pair):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        shttp.request.return_value = SEARCH_RESPONSE
        ahttp.request.return_value = SEARCH_RESPONSE

        sc.search.search(query="q", topic="news", count=3, include_images=False)
        await ac.search.search(query="q", topic="news", count=3, include_images=False)
        assert body(shttp) == body(ahttp)

    @pytest.mark.asyncio
    async def test_same_broad_wire_as_sync(self, sync_pair, async_pair):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        shttp.request.return_value = BROAD_RESPONSE
        ahttp.request.return_value = BROAD_RESPONSE

        sc.search.broad_search(query="q", max_queries=2, topic="news")
        await ac.search.broad_search(query="q", max_queries=2, topic="news")
        assert body(shttp) == body(ahttp)

    @pytest.mark.asyncio
    async def test_simple_search_still_works(self, async_pair):
        c, http = async_pair
        http.request.return_value = SEARCH_RESPONSE
        await c.search.simple_search("q", count=2)
        assert body(http) == {"query": "q", "count": 2}


class TestCallShapeIsATypeError:
    @pytest.mark.asyncio
    async def test_unknown_keyword(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.search.search(query="q", include_domain=["a.com"])
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_duplicate_query(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.search.search("q", query="q")
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_too_many_positionals(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.search.search(*["x"] * 40)
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_broad_search_unknown_keyword(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.search.broad_search(query="q", maxqueries=3)
        http.request.assert_not_called()


# ---- news / business search, async ------------------------------------------

NEWS_RESPONSE = {
    "code": 0, "msg": "success",
    "data": {"query": "q", "results": [], "subjects": [{"name": "S"}]},
    "meta": {},
}
BUSINESS_RESPONSE = {
    "code": 0, "msg": "success",
    "data": {"query": "q", "results": [], "entities": [{"name": "NVIDIA"}]},
    "meta": {},
}


@pytest.mark.asyncio
async def test_async_news_search_endpoint_and_body(async_pair):
    c, http = async_pair
    http.request.return_value = NEWS_RESPONSE

    r = await c.search.news_search(query="EU AI Act", count=3)

    assert http.request.call_args.kwargs["endpoint"] == "/news-search"
    assert body(http) == {"query": "EU AI Act", "count": 3}
    assert r.subjects == [{"name": "S"}]


@pytest.mark.asyncio
async def test_async_news_search_omits_subjects_when_unset(async_pair):
    c, http = async_pair
    http.request.return_value = NEWS_RESPONSE

    await c.search.news_search(query="q")

    # On by default at the API; our own copy would pin that default here.
    assert "subjects" not in body(http)
    assert "topic" not in body(http)


@pytest.mark.asyncio
async def test_async_business_search_endpoint_and_body(async_pair):
    c, http = async_pair
    http.request.return_value = BUSINESS_RESPONSE

    r = await c.search.business_search(query="Anthropic", entities={"count": 2})

    assert http.request.call_args.kwargs["endpoint"] == "/business-search"
    assert body(http)["entities"] == {"count": 2}
    assert r.entities == [{"name": "NVIDIA"}]


@pytest.mark.asyncio
async def test_async_and_sync_send_the_same_body(sync_pair, async_pair):
    """The two clients must not drift; same call, same bytes on the wire."""
    sc, shttp = sync_pair
    ac, ahttp = async_pair
    shttp.request.return_value = NEWS_RESPONSE
    ahttp.request.return_value = NEWS_RESPONSE

    kwargs = dict(query="q", count=4, language=["de"], time_range="week")
    sc.search.news_search(**kwargs)
    await ac.search.news_search(**kwargs)

    assert body(shttp) == body(ahttp)
    assert shttp.request.call_args.kwargs["endpoint"] == ahttp.request.call_args.kwargs["endpoint"]
