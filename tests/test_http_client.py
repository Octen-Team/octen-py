"""Core sync HTTP layer: success envelope, error mapping, transport exceptions."""

import httpx
import pytest

from octen.core.exceptions import (
    OctenAPIError,
    OctenAuthenticationError,
    OctenConnectionError,
    OctenRateLimitError,
    OctenTimeoutError,
)
from octen.core.http_client import HTTPClient

from ._transport_cases import TRANSPORT_CASES


def make_response(status_code, body=b"", headers=None, json_body=None):
    """An httpx.Response with a request attached, as the client always sees."""
    request = httpx.Request("POST", "https://api.octen.ai/search")
    if json_body is not None:
        return httpx.Response(status_code, json=json_body, headers=headers, request=request)
    return httpx.Response(status_code, content=body, headers=headers, request=request)


@pytest.fixture
def client():
    c = HTTPClient(base_url="https://api.octen.ai", api_key="test-key", max_retries=0)
    yield c
    c.close()


class TestSuccessEnvelope:
    def test_returns_a_normal_envelope(self, client):
        payload = {"code": 0, "msg": "success", "data": {"results": []}}
        assert client._handle_response(make_response(200, json_body=payload)) == payload

    @pytest.mark.parametrize("payload", [None, [], {}, 7])
    def test_rejects_a_malformed_success_body(self, client, payload):
        with pytest.raises(OctenAPIError) as excinfo:
            client._handle_response(make_response(200, json_body=payload))
        assert excinfo.value.status_code == 200

    def test_rejects_an_unparseable_success_body(self, client):
        with pytest.raises(OctenAPIError) as excinfo:
            client._handle_response(make_response(200, body=b"<html>nope</html>"))
        assert excinfo.value.status_code == 200

    def test_rejects_a_non_zero_business_code_on_http_200(self, client):
        with pytest.raises(OctenAPIError) as excinfo:
            client._handle_response(make_response(200, json_body={"code": 7, "msg": "bad"}))
        assert excinfo.value.status_code == 200
        assert excinfo.value.message == "bad"

    @pytest.mark.parametrize("code", ["7", None, True])
    def test_leaves_a_non_numeric_code_alone(self, client, code):
        payload = {"code": code, "data": {}}
        assert client._handle_response(make_response(200, json_body=payload)) == payload


class TestErrorMapping:
    def test_keeps_a_plain_text_error_body(self, client):
        with pytest.raises(OctenAPIError) as excinfo:
            client._handle_response(make_response(422, body=b"field 'urls' is required"))
        assert excinfo.value.message == "field 'urls' is required"

    def test_reads_a_nested_error_object(self, client):
        with pytest.raises(OctenAPIError) as excinfo:
            client._handle_response(
                make_response(400, json_body={"error": {"message": "nested detail"}})
            )
        assert excinfo.value.message == "nested detail"

    def test_401_is_an_authentication_error(self, client):
        with pytest.raises(OctenAuthenticationError):
            client._handle_response(make_response(401, json_body={"msg": "bad key"}))

    def test_429_carries_a_float_retry_after(self, client):
        with pytest.raises(OctenRateLimitError) as excinfo:
            client._handle_response(
                make_response(429, json_body={"msg": "slow"}, headers={"retry-after": "2"})
            )
        assert excinfo.value.retry_after == 2.0

    def test_429_with_an_http_date_does_not_raise_valueerror(self, client):
        with pytest.raises(OctenRateLimitError) as excinfo:
            client._handle_response(
                make_response(
                    429,
                    json_body={"msg": "slow"},
                    headers={"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"},
                )
            )
        assert excinfo.value.retry_after is not None

    def test_429_with_an_invalid_header_does_not_raise_valueerror(self, client):
        with pytest.raises(OctenRateLimitError) as excinfo:
            client._handle_response(
                make_response(429, json_body={"msg": "slow"}, headers={"retry-after": "whenever"})
            )
        assert excinfo.value.retry_after is None

    def test_preserves_a_raw_non_dict_error_body(self, client):
        with pytest.raises(OctenAPIError) as excinfo:
            client._handle_response(make_response(400, json_body=["a", "b"]))
        assert excinfo.value.response_data == ["a", "b"]


class TestTransportExceptions:
    def test_read_timeout_becomes_octen_timeout_error(self, client, monkeypatch):
        def boom(*args, **kwargs):
            raise httpx.ReadTimeout("read timed out")

        monkeypatch.setattr(client, "_get_client", lambda: _FakeClient(boom))
        with pytest.raises(OctenTimeoutError):
            client.request("POST", "/search", json={})

    def test_remote_protocol_error_becomes_connection_error(self, client, monkeypatch):
        def boom(*args, **kwargs):
            raise httpx.RemoteProtocolError("peer closed connection")

        monkeypatch.setattr(client, "_get_client", lambda: _FakeClient(boom))
        with pytest.raises(OctenConnectionError):
            client.request("POST", "/search", json={})

    def test_does_not_leak_httpx_exceptions(self, client, monkeypatch):
        def boom(*args, **kwargs):
            raise httpx.ConnectError("no route")

        monkeypatch.setattr(client, "_get_client", lambda: _FakeClient(boom))
        with pytest.raises(OctenConnectionError):
            client.request("POST", "/search", json={})


class _FakeClient:
    """Minimal stand-in for httpx.Client whose request() raises."""

    def __init__(self, request_impl):
        self.request = request_impl



def _raising(exc_factory, counter):
    def boom(*args, **kwargs):
        counter["n"] += 1
        raise exc_factory()

    return boom


class TestRequestSentMapping:
    """httpx failures record whether the request had been sent."""

    @pytest.mark.parametrize("exc_factory,octen_cls,sent", TRANSPORT_CASES)
    def test_mapping(self, client, monkeypatch, exc_factory, octen_cls, sent):
        n = {"n": 0}
        monkeypatch.setattr(client, "_get_client", lambda: _FakeClient(_raising(exc_factory, n)))
        with pytest.raises(octen_cls) as excinfo:
            client.request("POST", "/search", json={})
        assert excinfo.value.request_sent is sent

    @pytest.mark.parametrize("exc_factory,octen_cls,sent", TRANSPORT_CASES)
    def test_original_error_is_the_cause(self, client, monkeypatch, exc_factory, octen_cls, sent):
        original = exc_factory()
        boom = _raising(lambda: original, {"n": 0})
        monkeypatch.setattr(client, "_get_client", lambda: _FakeClient(boom))
        with pytest.raises(octen_cls) as excinfo:
            client.request("POST", "/search", json={})
        assert excinfo.value.__cause__ is original


class TestRetryAfterSend:
    """retry_after_send reaches the HTTP client's retry loop."""

    @pytest.mark.parametrize(
        "exc_factory,octen_cls,calls",
        [
            (lambda: httpx.ReadTimeout("read"), OctenTimeoutError, 3),
            (lambda: httpx.RemoteProtocolError("peer closed"), OctenConnectionError, 3),
            (lambda: httpx.ConnectError("refused"), OctenConnectionError, 3),
        ],
    )
    def test_default_retries_everything_as_before(self, monkeypatch, exc_factory, octen_cls, calls):
        monkeypatch.setattr("octen.core.retry.time.sleep", lambda s: None)
        c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=2)
        n = {"n": 0}
        monkeypatch.setattr(c, "_get_client", lambda: _FakeClient(_raising(exc_factory, n)))
        with pytest.raises(octen_cls):
            c.request("POST", "/search", json={})
        assert n["n"] == calls

    @pytest.mark.parametrize(
        "exc_factory,octen_cls,calls",
        [
            (lambda: httpx.ReadTimeout("read"), OctenTimeoutError, 1),
            (lambda: httpx.RemoteProtocolError("peer closed"), OctenConnectionError, 1),
            (lambda: httpx.ReadError("reset"), OctenConnectionError, 1),
            (lambda: httpx.ConnectTimeout("connect"), OctenTimeoutError, 3),
            (lambda: httpx.ConnectError("refused"), OctenConnectionError, 3),
        ],
    )
    def test_disabled_skips_only_after_send_failures(
        self, monkeypatch, exc_factory, octen_cls, calls
    ):
        monkeypatch.setattr("octen.core.retry.time.sleep", lambda s: None)
        c = HTTPClient(
            base_url="https://api.octen.ai", api_key="k", max_retries=2, retry_after_send=False
        )
        n = {"n": 0}
        monkeypatch.setattr(c, "_get_client", lambda: _FakeClient(_raising(exc_factory, n)))
        with pytest.raises(octen_cls):
            c.request("POST", "/search", json={})
        assert n["n"] == calls

    def test_per_call_timeout_respects_flag(self, monkeypatch):
        monkeypatch.setattr("octen.core.retry.time.sleep", lambda s: None)
        c = HTTPClient(
            base_url="https://api.octen.ai", api_key="k", max_retries=2, retry_after_send=False
        )
        n = {"n": 0}
        boom = _raising(lambda: httpx.ReadTimeout("read"), n)
        monkeypatch.setattr(c, "_get_client", lambda: _FakeClient(boom))
        with pytest.raises(OctenTimeoutError):
            c.request("POST", "/search", timeout=0.5, json={})
        assert n["n"] == 1
