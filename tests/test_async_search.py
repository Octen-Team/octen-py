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
    @pytest.mark.parametrize("name", ["search", "broad_search", "simple_search", "search_premier"])
    def test_async_signature_matches_sync(self, name):
        sync_sig = inspect.signature(getattr(SearchResource, name))
        async_sig = inspect.signature(getattr(AsyncSearchResource, name))

        assert list(async_sig.parameters) == list(sync_sig.parameters)
        for param, sync_param in sync_sig.parameters.items():
            assert async_sig.parameters[param].default == sync_param.default
            assert async_sig.parameters[param].kind == sync_param.kind


class TestPositionalBinding:
    @pytest.mark.asyncio
    async def test_query_binds_positionally(self, async_pair):
        c, http = async_pair
        http.request.return_value = SEARCH_RESPONSE
        await c.search.search("q")
        assert body(http)["query"] == "q"

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "name,args",
        [
            ("search", ("q", 3)),
            ("search", ("q", None, None, None, None, None, None, "2024-01-01")),
            ("broad_search", ("q", 3)),
            ("broad_search", ("q", None, 5)),
        ],
        ids=["search-count", "search-old-time-slot", "broad-max_queries", "broad-count"],
    )
    async def test_options_after_query_are_keyword_only(self, sync_pair, async_pair, name, args):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        with pytest.raises(TypeError):
            getattr(sc.search, name)(*args)
        with pytest.raises(TypeError):
            await getattr(ac.search, name)(*args)
        shttp.request.assert_not_called()
        ahttp.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_same_wire_as_sync(self, sync_pair, async_pair):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        shttp.request.return_value = SEARCH_RESPONSE
        ahttp.request.return_value = SEARCH_RESPONSE

        sc.search.search(query="q", format="markdown", count=3, include_images=False)
        await ac.search.search(query="q", format="markdown", count=3, include_images=False)
        assert body(shttp) == body(ahttp)

    @pytest.mark.asyncio
    async def test_same_broad_wire_as_sync(self, sync_pair, async_pair):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        shttp.request.return_value = BROAD_RESPONSE
        ahttp.request.return_value = BROAD_RESPONSE

        sc.search.broad_search(query="q", max_queries=2, format="markdown")
        await ac.search.broad_search(query="q", max_queries=2, format="markdown")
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

    r = await c.search.business_search(query="Anthropic", entities={"count": 2}, records={"count": 3})

    assert http.request.call_args.kwargs["endpoint"] == "/business-search"
    assert body(http)["entities"] == {"count": 2}
    assert body(http)["records"] == {"count": 3}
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


def test_every_async_resource_annotation_resolves():
    """Async resources must not annotate with names the module never imports.

    A string annotation is never evaluated, so nothing fails at runtime, but
    `get_type_hints` raises and every type checker and IDE sees a broken
    signature.

    Scoped to the resource classes, which are the public surface where a
    signature is read. `AsyncHTTPClient.stream_request` defers its import the
    same way on purpose and is left alone.
    """
    import inspect
    import typing

    import octen.async_client as mod
    from octen.resources.base import Resource

    broken = []
    for name, cls in vars(mod).items():
        if not (inspect.isclass(cls) and name.startswith("Async") and issubclass(cls, Resource)):
            continue
        for attr in dir(cls):
            if attr.startswith("_"):
                continue
            fn = getattr(cls, attr, None)
            if not callable(fn):
                continue
            try:
                typing.get_type_hints(fn)
            except Exception as exc:  # NameError in practice
                broken.append(f"{name}.{attr}: {type(exc).__name__}: {exc}")

    assert broken == [], "unresolvable annotations:\n" + "\n".join(broken)


def test_new_async_methods_match_their_sync_parameters():
    """The two clients must declare the same parameters, not just send the same body."""
    import typing

    from octen.async_client import AsyncPlaceSearchResource, AsyncSearchResource
    from octen.resources.place_search import PlaceSearchResource
    from octen.resources.search import SearchResource

    for sc, sm, ac, am in [
        (SearchResource, "news_search", AsyncSearchResource, "news_search"),
        (SearchResource, "business_search", AsyncSearchResource, "business_search"),
        (PlaceSearchResource, "search", AsyncPlaceSearchResource, "search"),
        (SearchResource, "pulse_search", AsyncSearchResource, "pulse_search"),
    ]:
        sync = {k: v for k, v in typing.get_type_hints(getattr(sc, sm)).items() if k != "return"}
        asyn = {k: v for k, v in typing.get_type_hints(getattr(ac, am)).items() if k != "return"}
        assert sync == asyn, f"{ac.__name__}.{am} parameters drifted from {sc.__name__}.{sm}"


PULSE_RESPONSE = {
    "code": 0, "msg": "success",
    "data": {"query": "github docs", "results": [{"title": "GitHub Docs", "url": "github.com/docs"}]},
    "meta": {"usage": {"billed_mode": "lite"}},
}


@pytest.mark.asyncio
async def test_async_pulse_search_endpoint_and_body(async_pair):
    c, http = async_pair
    http.request.return_value = PULSE_RESPONSE

    r = await c.search.pulse_search("github docs", mode="standard", count=3)

    assert http.request.call_args.kwargs["endpoint"] == "/pulse-search"
    assert body(http) == {"query": "github docs", "mode": "standard", "count": 3}
    assert r.results[0]["url"] == "github.com/docs"


@pytest.mark.asyncio
async def test_async_pulse_omits_mode_when_unset(sync_pair, async_pair):
    """lite is the API's default; sending our own copy would pin it here."""
    sc, shttp = sync_pair
    ac, ahttp = async_pair
    shttp.request.return_value = PULSE_RESPONSE
    ahttp.request.return_value = PULSE_RESPONSE

    sc.search.pulse_search("youtube")
    await ac.search.pulse_search("youtube")

    assert body(shttp) == body(ahttp) == {"query": "youtube"}


class TestResultType:
    @pytest.mark.asyncio
    async def test_search_sends_result_type_at_top_level(self, async_pair):
        c, http = async_pair
        http.request.return_value = SEARCH_RESPONSE
        await c.search.search(query="q", result_type="dynamic")
        assert body(http) == {"query": "q", "result_type": "dynamic"}

    @pytest.mark.asyncio
    async def test_search_omits_result_type_when_unset(self, async_pair):
        c, http = async_pair
        http.request.return_value = SEARCH_RESPONSE
        await c.search.search(query="q")
        assert body(http) == {"query": "q"}

    @pytest.mark.asyncio
    async def test_broad_search_nests_result_type_in_search_options(self, async_pair):
        c, http = async_pair
        http.request.return_value = BROAD_RESPONSE
        await c.search.broad_search(query="q", result_type="dynamic")
        assert body(http) == {"query": "q", "search_options": {"result_type": "dynamic"}}

    @pytest.mark.asyncio
    async def test_broad_search_unset_keeps_search_options_absent(self, async_pair):
        c, http = async_pair
        http.request.return_value = BROAD_RESPONSE
        await c.search.broad_search(query="q")
        assert body(http) == {"query": "q"}

    @pytest.mark.asyncio
    @pytest.mark.parametrize("value", ["fast", "Dynamic", "", " "])
    async def test_search_rejects_other_values_before_sending(self, async_pair, value):
        from octen.core.exceptions import OctenValidationError

        c, http = async_pair
        with pytest.raises(OctenValidationError):
            await c.search.search(query="q", result_type=value)
        http.request.assert_not_called()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("value", ["fast", "Dynamic", "", " "])
    async def test_broad_search_rejects_other_values_before_sending(self, async_pair, value):
        from octen.core.exceptions import OctenValidationError

        c, http = async_pair
        with pytest.raises(OctenValidationError):
            await c.search.broad_search(query="q", result_type=value)
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_same_wire_as_sync(self, sync_pair, async_pair):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        shttp.request.return_value = SEARCH_RESPONSE
        ahttp.request.return_value = SEARCH_RESPONSE
        sc.search.search(query="q", result_type="dynamic")
        await ac.search.search(query="q", result_type="dynamic")
        assert body(shttp) == body(ahttp)

        shttp.request.return_value = BROAD_RESPONSE
        ahttp.request.return_value = BROAD_RESPONSE
        sc.search.broad_search(query="q", result_type="dynamic")
        await ac.search.broad_search(query="q", result_type="dynamic")
        assert body(shttp) == body(ahttp)
