"""Core async HTTP layer. Mirrors tests/test_http_client.py — the two must agree."""

import httpx
import pytest

from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import (
    OctenAPIError,
    OctenAuthenticationError,
    OctenConnectionError,
    OctenRateLimitError,
    OctenTimeoutError,
)
from octen.core.http_client import HTTPClient


def make_response(status_code, body=b"", headers=None, json_body=None):
    request = httpx.Request("POST", "https://api.octen.ai/search")
    if json_body is not None:
        return httpx.Response(status_code, json=json_body, headers=headers, request=request)
    return httpx.Response(status_code, content=body, headers=headers, request=request)


@pytest.fixture
def async_client():
    return AsyncHTTPClient(base_url="https://api.octen.ai", api_key="test-key", max_retries=0)


@pytest.fixture
def sync_client():
    c = HTTPClient(base_url="https://api.octen.ai", api_key="test-key", max_retries=0)
    yield c
    c.close()


def raised(client, response):
    """Return the exception _handle_response raises, or None."""
    try:
        client._handle_response(response)
    except Exception as exc:  # noqa: BLE001 — the point is to compare families
        return exc
    return None


class TestAsyncSuccessEnvelope:
    def test_returns_a_normal_envelope(self, async_client):
        payload = {"code": 0, "msg": "success", "data": {"results": []}}
        assert async_client._handle_response(make_response(200, json_body=payload)) == payload

    @pytest.mark.parametrize("payload", [None, [], {}, 7])
    def test_rejects_a_malformed_success_body(self, async_client, payload):
        with pytest.raises(OctenAPIError) as excinfo:
            async_client._handle_response(make_response(200, json_body=payload))
        assert excinfo.value.status_code == 200

    def test_rejects_a_non_zero_business_code_on_http_200(self, async_client):
        with pytest.raises(OctenAPIError) as excinfo:
            async_client._handle_response(make_response(200, json_body={"code": 7, "msg": "bad"}))
        assert excinfo.value.status_code == 200
        assert excinfo.value.message == "bad"


class TestAsyncErrorMapping:
    def test_401_is_an_authentication_error(self, async_client):
        with pytest.raises(OctenAuthenticationError):
            async_client._handle_response(make_response(401, json_body={"msg": "bad key"}))

    def test_429_carries_a_float_retry_after(self, async_client):
        with pytest.raises(OctenRateLimitError) as excinfo:
            async_client._handle_response(
                make_response(429, json_body={"msg": "slow"}, headers={"retry-after": "2"})
            )
        assert excinfo.value.retry_after == 2.0

    def test_429_with_an_invalid_header_does_not_raise_valueerror(self, async_client):
        with pytest.raises(OctenRateLimitError) as excinfo:
            async_client._handle_response(
                make_response(429, json_body={"msg": "slow"}, headers={"retry-after": "whenever"})
            )
        assert excinfo.value.retry_after is None

    def test_keeps_a_plain_text_error_body(self, async_client):
        with pytest.raises(OctenAPIError) as excinfo:
            async_client._handle_response(make_response(422, body=b"field 'urls' is required"))
        assert excinfo.value.message == "field 'urls' is required"


class TestSyncAsyncParity:
    """The same response must produce the same exception either way."""

    @pytest.mark.parametrize(
        "response_kwargs",
        [
            {"status_code": 200, "json_body": {}},
            {"status_code": 200, "json_body": [1, 2]},
            {"status_code": 200, "json_body": {"code": 7, "msg": "bad"}},
            {"status_code": 400, "json_body": {"error": {"message": "nested"}}},
            {"status_code": 401, "json_body": {"msg": "bad key"}},
            {"status_code": 422, "body": b"plain text problem"},
            {"status_code": 500, "json_body": {"detail": "boom"}},
        ],
    )
    def test_same_exception_type_and_message(self, sync_client, async_client, response_kwargs):
        sync_err = raised(sync_client, make_response(**response_kwargs))
        async_err = raised(async_client, make_response(**response_kwargs))

        assert type(sync_err) is type(async_err)
        assert getattr(sync_err, "message", None) == getattr(async_err, "message", None)
        assert getattr(sync_err, "status_code", None) == getattr(async_err, "status_code", None)
        assert getattr(sync_err, "response_data", None) == getattr(
            async_err, "response_data", None
        )

    def test_retry_after_parity(self, sync_client, async_client):
        response_kwargs = dict(
            status_code=429, json_body={"msg": "slow"}, headers={"retry-after": "3"}
        )
        sync_err = raised(sync_client, make_response(**response_kwargs))
        async_err = raised(async_client, make_response(**response_kwargs))
        assert sync_err.retry_after == async_err.retry_after == 3.0


class TestAsyncTransportExceptions:
    @pytest.mark.asyncio
    async def test_read_timeout_becomes_octen_timeout_error(self, async_client, monkeypatch):
        async def boom(*args, **kwargs):
            raise httpx.ReadTimeout("read timed out")

        monkeypatch.setattr(async_client._client, "request", boom)
        with pytest.raises(OctenTimeoutError):
            await async_client.request("POST", "/search", json={})
        await async_client.close()

    @pytest.mark.asyncio
    async def test_remote_protocol_error_becomes_connection_error(self, async_client, monkeypatch):
        async def boom(*args, **kwargs):
            raise httpx.RemoteProtocolError("peer closed connection")

        monkeypatch.setattr(async_client._client, "request", boom)
        with pytest.raises(OctenConnectionError):
            await async_client.request("POST", "/search", json={})
        await async_client.close()


class TestAsyncRetryOnTimeout:
    """Async parity for retry_on_timeout."""

    @staticmethod
    def _timing_out(counter):
        async def boom(*args, **kwargs):
            counter["n"] += 1
            raise httpx.ReadTimeout("read timed out")

        return boom

    @staticmethod
    async def _no_sleep(s):
        return None

    @pytest.mark.asyncio
    async def test_async_http_client_default_retries_timeout(self, monkeypatch):
        monkeypatch.setattr("asyncio.sleep", self._no_sleep)
        c = AsyncHTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=2)
        n = {"n": 0}
        monkeypatch.setattr(c._client, "request", self._timing_out(n))
        with pytest.raises(OctenTimeoutError):
            await c.request("POST", "/search", json={})
        await c.close()
        assert n["n"] == 3

    @pytest.mark.asyncio
    async def test_async_http_client_timeout_not_retried_when_disabled(self, monkeypatch):
        monkeypatch.setattr("asyncio.sleep", self._no_sleep)
        c = AsyncHTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=2, retry_on_timeout=False)
        n = {"n": 0}
        monkeypatch.setattr(c._client, "request", self._timing_out(n))
        with pytest.raises(OctenTimeoutError):
            await c.request("POST", "/search", json={})
        await c.close()
        assert n["n"] == 1
