"""The public exception boundary of every resource method.

Two promises, sync and async alike:

* a bad *value* on an already-bound parameter raises OctenValidationError —
  never a raw pydantic.ValidationError;
* a 2xx body that cannot build the endpoint's response model raises
  OctenAPIError(status_code=200) — never a pydantic.ValidationError or an
  internal TypeError.

A wrong *call shape* (unknown keyword, duplicate or extra positional) stays a
plain Python TypeError: that is the language's job, not ours.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import ValidationError as PydanticValidationError

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenAPIError, OctenValidationError
from octen.core.http_client import HTTPClient


@pytest.fixture
def client():
    http = MagicMock(spec=HTTPClient)
    c = Octen(api_key="test-key")
    c._http_client = http
    for name in (
        "search", "embedding", "vl_embedding", "chat",
        "extract", "image_search", "video_search",
    ):
        getattr(c, name)._client = http
    return c


@pytest.fixture
def async_client():
    http = MagicMock(spec=AsyncHTTPClient)
    http.request = AsyncMock()
    c = AsyncOcten(api_key="test-key")
    c._http_client = http
    for name in (
        "search", "embedding", "vl_embedding", "chat",
        "extract", "image_search", "video_search",
    ):
        getattr(c, name)._client = http
    return c


def bad_value_calls(c):
    """One out-of-contract value per resource, as the caller would write it."""
    return {
        "extract timeout": lambda: c.extract.extract(urls=["https://a.com"], timeout=0),
        "extract timeout high": lambda: c.extract.extract(urls=["https://a.com"], timeout=61),
        "extract mode": lambda: c.extract.extract(urls=["https://a.com"], mode="fast"),
        "extract max_links": lambda: c.extract.extract(
            urls=["https://a.com"], include_links={"max_links": 1001}
        ),
        "embedding dimension": lambda: c.embedding.create(input="hi", dimension=0),
        "chat verbosity": lambda: c.chat.create(
            messages=[{"role": "user", "content": "hi"}], model="m", verbosity="loud"
        ),
        "search format": lambda: c.search.search(query="hi", format="html"),
        "image count": lambda: c.image_search.search(query="cats", count=0),
        "video count": lambda: c.video_search.search(query="cats", count=99),
    }


class TestSyncValueValidation:
    @pytest.mark.parametrize("name", [
        "extract timeout", "extract timeout high", "extract mode", "extract max_links",
        "embedding dimension", "chat verbosity", "search format", "image count",
        "video count",
    ])
    def test_bad_value_raises_octen_validation_error(self, client, name):
        call = bad_value_calls(client)[name]
        with pytest.raises(OctenValidationError) as excinfo:
            call()
        assert excinfo.value.errors
        client._http_client.request.assert_not_called()

    def test_pydantic_validation_error_never_escapes(self, client):
        with pytest.raises(OctenValidationError) as excinfo:
            client.search.search(query="hi", format="html")
        assert not isinstance(excinfo.value, PydanticValidationError)
        assert isinstance(excinfo.value.__cause__, PydanticValidationError)


class TestAsyncValueValidation:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("name", [
        "extract timeout", "extract mode", "extract max_links", "embedding dimension",
        "chat verbosity", "search format", "image count", "video count",
    ])
    async def test_bad_value_raises_octen_validation_error(self, async_client, name):
        call = bad_value_calls(async_client)[name]
        with pytest.raises(OctenValidationError):
            await call()
        async_client._http_client.request.assert_not_called()


class TestMalformedSuccessResponse:
    """A body that passes the envelope guard but cannot build the response model."""

    CASES = {
        "search": ("search", lambda c: c.search.search(query="hi")),
        "broad_search": ("search", lambda c: c.search.broad_search(query="hi")),
        "embedding": ("embedding", lambda c: c.embedding.create(input="hi")),
        "extract": ("extract", lambda c: c.extract.extract(urls=["https://a.com"])),
        "chat": ("chat", lambda c: c.chat.create(
            messages=[{"role": "user", "content": "hi"}], model="m"
        )),
    }

    @pytest.mark.parametrize("name", list(CASES))
    def test_raises_octen_api_error_with_status_200(self, client, name):
        _, call = self.CASES[name]
        # Non-empty object, so the core envelope guard lets it through, but the
        # response model cannot be built from it.
        client._http_client.request.return_value = {"unexpected": ["shape"]}

        with pytest.raises(OctenAPIError) as excinfo:
            call(client)

        assert excinfo.value.status_code == 200
        assert isinstance(excinfo.value.__cause__, (PydanticValidationError, TypeError))

    @pytest.mark.asyncio
    @pytest.mark.parametrize("name", list(CASES))
    async def test_async_raises_octen_api_error_with_status_200(self, async_client, name):
        _, call = self.CASES[name]
        async_client._http_client.request.return_value = {"unexpected": ["shape"]}

        with pytest.raises(OctenAPIError) as excinfo:
            await call(async_client)

        assert excinfo.value.status_code == 200


class TestCallShapeStaysTypeError:
    def test_unknown_keyword_is_a_type_error(self, client):
        with pytest.raises(TypeError):
            client.search.search(query="hi", typo=1)

    def test_too_many_positionals_is_a_type_error(self, client):
        with pytest.raises(TypeError):
            client.embedding.create("hi", "model", 1, "query", True, 1.0, "extra")
