"""Monitor API resource (async). Mirrors tests/test_monitors.py for the shared logic."""

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from octen import AsyncOcten, OctenValidationError
from octen.async_client import AsyncMonitorsResource
from octen.core.async_http_client import AsyncHTTPClient

DATA = Path(__file__).parent / "data" / "monitors"


def sample(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


@pytest.fixture
def http():
    m = AsyncMock(spec=AsyncHTTPClient)
    m.request.return_value = sample("get")
    return m


@pytest.mark.asyncio
async def test_m1_create(http):
    http.request.return_value = sample("create_topic")
    r = await AsyncMonitorsResource(http).create(type="topic", topic={"query": "q"})
    k = http.request.call_args.kwargs
    assert (k["method"], k["endpoint"], k["json"], k["idempotent"]) == ("POST", "/monitors", {"type": "topic", "topic": {"query": "q"}}, False)
    assert r.data.monitor_id


@pytest.mark.asyncio
async def test_m4_update_and_t2_null(http):
    await AsyncMonitorsResource(http).update("mon_1", status="paused", condition=None)
    k = http.request.call_args.kwargs
    assert (k["method"], k["endpoint"], k["json"], k["idempotent"]) == ("PATCH", "/monitors/mon_1", {"status": "paused", "condition": None}, False)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "call,method,endpoint",
    [
        (lambda m: m.delete("mon_1"), "DELETE", "/monitors/mon_1"),
        (lambda m: m.trigger("mon_1"), "POST", "/monitors/mon_1/trigger"),
    ],
)
async def test_r1_writes_are_non_idempotent(http, call, method, endpoint):
    http.request.return_value = sample("trigger" if endpoint.endswith("/trigger") else "delete")
    await call(AsyncMonitorsResource(http))
    k = http.request.call_args.kwargs
    assert (k["method"], k["endpoint"], k["idempotent"]) == (method, endpoint, False)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "call,endpoint",
    [
        (lambda m: m.list(), "/monitors"),
        (lambda m: m.get("mon_1"), "/monitors/mon_1"),
        (lambda m: m.list_runs("mon_1"), "/monitors/mon_1/runs"),
        (lambda m: m.get_run("mon_1", "run_9"), "/monitors/mon_1/runs/run_9"),
        (lambda m: m.list_events("mon_1"), "/monitors/mon_1/events"),
    ],
)
async def test_reads(http, call, endpoint):
    http.request.return_value = sample({"/monitors": "list", "/monitors/mon_1": "get", "/monitors/mon_1/runs": "list_runs",
                                        "/monitors/mon_1/runs/run_9": "get_run", "/monitors/mon_1/events": "list_events"}[endpoint])
    await call(AsyncMonitorsResource(http))
    k = http.request.call_args.kwargs
    assert (k["method"], k["endpoint"]) == ("GET", endpoint)
    assert k.get("idempotent", True) is True


@pytest.mark.asyncio
async def test_validation_is_shared(http):
    with pytest.raises(OctenValidationError):
        await AsyncMonitorsResource(http).create(type="topic")
    with pytest.raises(OctenValidationError):
        await AsyncMonitorsResource(http).get(" ")
    http.request.assert_not_called()


@pytest.mark.asyncio
async def test_async_client_exposes_monitors():
    c = AsyncOcten(api_key="k")
    assert isinstance(c.monitors, AsyncMonitorsResource)
    await c.close()
