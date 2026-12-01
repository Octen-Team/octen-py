"""Retry rules for non-idempotent requests (Monitor create/update/delete/trigger).

The server has no idempotency key, so a write is retried only when it surely did not
reach the server: a pre-send connection error, or a 429 (rejected before it ran).
"""

import asyncio

import httpx
import pytest

from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import (
    OctenAPIError,
    OctenConnectionError,
    OctenTimeoutError,
)
from octen.core.http_client import HTTPClient

OK = {"code": 0, "msg": "success", "request_id": "r1", "data": {"monitor_id": "mon_1"}}


def _resp(status, body, headers=None):
    return httpx.Response(
        status, json=body, headers=headers, request=httpx.Request("POST", "https://api.octen.ai/monitors")
    )


def _script(outcomes, calls):
    """A fake request(): each call pops the next outcome (a response or an exception factory)."""

    def request(*args, **kwargs):
        calls.append(kwargs.get("method"))
        out = outcomes.pop(0)
        if callable(out):
            raise out()
        return out

    return request


class _Fake:
    def __init__(self, request):
        self.request = request


class _AsyncFake:
    def __init__(self, request):
        async def arequest(*args, **kwargs):
            return request(*args, **kwargs)

        self.request = arequest


ERR_500 = lambda: _resp(500, {"code": 500, "msg": "boom", "request_id": "r"})  # noqa: E731
ERR_408 = lambda: _resp(408, {"code": 408, "msg": "timeout", "request_id": "r"})  # noqa: E731
ERR_429 = lambda: _resp(429, {"code": 429, "msg": "slow down", "request_id": "r"}, {"Retry-After": "0"})  # noqa: E731
OK_RESP = lambda: _resp(200, OK)  # noqa: E731

# (case id, method, idempotent, outcomes, expected calls, expected error or None)
CASES = [
    ("R1-create", "POST", False, [ERR_500(), OK_RESP()], 1, OctenAPIError),
    ("R1-update", "PATCH", False, [ERR_500(), OK_RESP()], 1, OctenAPIError),
    ("R1-delete", "DELETE", False, [ERR_500(), OK_RESP()], 1, OctenAPIError),
    ("R1-trigger", "POST", False, [ERR_500(), OK_RESP()], 1, OctenAPIError),
    ("R2", "POST", False, [ERR_408(), OK_RESP()], 1, OctenAPIError),
    ("R3", "POST", False, [ERR_429(), OK_RESP()], 2, None),
    ("R4", "POST", False, [lambda: httpx.ConnectError("refused"), OK_RESP()], 2, None),
    ("R5", "POST", False, [lambda: httpx.ReadTimeout("read"), OK_RESP()], 1, OctenTimeoutError),
    ("R5-dropped", "POST", False, [lambda: httpx.ReadError("reset"), OK_RESP()], 1, OctenConnectionError),
    ("R6", "GET", True, [ERR_500(), OK_RESP()], 2, None),
]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("octen.core.retry.time.sleep", lambda s: None)

    async def fast(s):
        return None

    monkeypatch.setattr(asyncio, "sleep", fast)


@pytest.mark.parametrize("case,method,idempotent,outcomes,want_calls,want_err", CASES, ids=[c[0] for c in CASES])
def test_sync_retry_matrix(monkeypatch, case, method, idempotent, outcomes, want_calls, want_err):
    # Default retry_after_send=True: R5 must still not retry a write.
    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=3)
    calls = []
    fake = _Fake(_script(list(outcomes), calls))  # one script across retries
    monkeypatch.setattr(c, "_get_client", lambda: fake)
    if want_err:
        with pytest.raises(want_err):
            c.request(method, "/monitors", json={}, idempotent=idempotent)
    else:
        assert c.request(method, "/monitors", json={}, idempotent=idempotent)["data"]["monitor_id"] == "mon_1"
    assert len(calls) == want_calls
    c.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("case,method,idempotent,outcomes,want_calls,want_err", CASES, ids=[c[0] for c in CASES])
async def test_async_retry_matrix(case, method, idempotent, outcomes, want_calls, want_err):
    c = AsyncHTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=3)
    calls = []
    c._client = _AsyncFake(_script(list(outcomes), calls))
    if want_err:
        with pytest.raises(want_err):
            await c.request(method, "/monitors", json={}, idempotent=idempotent)
    else:
        assert (await c.request(method, "/monitors", json={}, idempotent=idempotent))["data"]["monitor_id"] == "mon_1"
    assert len(calls) == want_calls


def test_idempotent_flag_is_not_passed_to_httpx(monkeypatch):
    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
    seen = {}

    def request(*args, **kwargs):
        seen.update(kwargs)
        return OK_RESP()

    monkeypatch.setattr(c, "_get_client", lambda: _Fake(request))
    c.request("POST", "/monitors", json={}, idempotent=False)
    assert "idempotent" not in seen
    c.close()


def test_api_error_exposes_numeric_code(monkeypatch):
    # Body shape from a production trigger while the first run was still going (409101).
    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
    body = {"code": 409101, "msg": "Previous run still in progress", "request_id": "20261130073827906BRWE5WBQCB"}
    # Production sends the id both in the body and as x-request-id (Task 0 sample log).
    headers = {"x-request-id": body["request_id"]}
    monkeypatch.setattr(c, "_get_client", lambda: _Fake(lambda *a, **k: _resp(409, body, headers)))
    with pytest.raises(OctenAPIError) as exc:
        c.request("POST", "/monitors/mon_1/trigger", idempotent=False)
    assert exc.value.code == 409101
    assert exc.value.request_id == "20261130073827906BRWE5WBQCB"
    assert exc.value.status_code == 409
    c.close()


def test_api_error_code_is_none_without_a_numeric_code():
    assert OctenAPIError("x", status_code=500, response_data={"msg": "no code"}).code is None
    assert OctenAPIError("x", status_code=500, response_data={"code": "E1"}).code is None
    assert OctenAPIError("x", status_code=500, response_data=None).code is None
