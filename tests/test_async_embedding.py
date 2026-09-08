"""Async embedding parity: same signature, same wire, same exceptions as sync."""

import inspect

import pytest
from unittest.mock import AsyncMock, MagicMock

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient
from octen.resources.embedding import EmbeddingResource

RESPONSE = {
    "code": 0,
    "msg": "success",
    "data": {"model": "octen-embedding-4b", "results": [{"index": 0, "embedding": [0.1, 0.2]}]},
    "meta": {},
}


@pytest.fixture
def sync_pair():
    http = MagicMock(spec=HTTPClient)
    http.request.return_value = RESPONSE
    c = Octen(api_key="test-key")
    c._http_client = http
    c.embedding._client = http
    return c, http


@pytest.fixture
def async_pair():
    http = MagicMock(spec=AsyncHTTPClient)
    http.request = AsyncMock(return_value=RESPONSE)
    c = AsyncOcten(api_key="test-key")
    c._http_client = http
    c.embedding._client = http
    return c, http


def body(http):
    return http.request.call_args.kwargs["json"]


class TestAsyncSignatureParity:
    def test_create_signature_matches_sync(self):
        sync_sig = inspect.signature(EmbeddingResource.create)
        async_sig = inspect.signature(_async_create())

        assert list(async_sig.parameters) == list(sync_sig.parameters)
        for name, sync_param in sync_sig.parameters.items():
            assert async_sig.parameters[name].default == sync_param.default

    @pytest.mark.asyncio
    async def test_accepts_input_positionally(self, async_pair):
        c, http = async_pair
        await c.embedding.create("hello")
        assert body(http)["input"] == ["hello"]

    @pytest.mark.asyncio
    async def test_accepts_input_by_keyword(self, async_pair):
        c, http = async_pair
        await c.embedding.create(input="hello")
        assert body(http)["input"] == ["hello"]

    @pytest.mark.asyncio
    async def test_positional_arguments_bind_in_order(self, async_pair):
        c, http = async_pair
        await c.embedding.create("hello", "octen-embedding-4b", 768, "query")
        payload = body(http)
        assert payload["model"] == "octen-embedding-4b"
        assert payload["dimension"] == 768
        assert payload["input_type"] == "query"

    @pytest.mark.asyncio
    async def test_unknown_keyword_is_a_type_error(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.embedding.create(input="hello", typo=1)
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_duplicate_input_is_a_type_error(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.embedding.create("hello", input="hello")
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_too_many_positionals_is_a_type_error(self, async_pair):
        c, http = async_pair
        with pytest.raises(TypeError):
            await c.embedding.create("hello", "m", 1, "query", True, 1.0, "extra")
        http.request.assert_not_called()


class TestAsyncWireParity:
    @pytest.mark.asyncio
    async def test_same_wire_as_sync_for_a_string_input(self, sync_pair, async_pair):
        sc, shttp = sync_pair
        ac, ahttp = async_pair
        sc.embedding.create(input="hello", model="octen-embedding-4b")
        await ac.embedding.create(input="hello", model="octen-embedding-4b")
        assert body(shttp) == body(ahttp)

    @pytest.mark.asyncio
    async def test_embed_query_sends_an_array(self, async_pair):
        c, http = async_pair
        await c.embedding.embed_query("hello")
        assert body(http)["input"] == ["hello"]
        assert body(http)["input_type"] == "query"

    @pytest.mark.asyncio
    async def test_embed_documents_sends_the_list(self, async_pair):
        c, http = async_pair
        await c.embedding.embed_documents(["a", "b"])
        assert body(http)["input"] == ["a", "b"]


class TestAsyncEmptyInputRejection:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("value", ["", "   ", [], ["ok", ""], ["  "], [""]])
    async def test_empty_input_fails_before_the_request(self, async_pair, value):
        c, http = async_pair
        with pytest.raises(OctenValidationError):
            await c.embedding.create(input=value)
        http.request.assert_not_called()

    @pytest.mark.asyncio
    async def test_empty_embed_query_fails_before_the_request(self, async_pair):
        c, http = async_pair
        with pytest.raises(OctenValidationError):
            await c.embedding.embed_query("   ")
        http.request.assert_not_called()


def _async_create():
    """The async create method, resolved without instantiating a client."""
    from octen.async_client import AsyncEmbeddingResource

    return AsyncEmbeddingResource.create
