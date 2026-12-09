"""JSON has no NaN or infinity: every request rejects them before anything is sent."""

import asyncio
import json

import httpx
import pytest

from octen import AsyncOcten, Octen, OctenValidationError

NAN, INF = float("nan"), float("inf")
MESSAGES = [{"role": "user", "content": "q"}]
TASK = {"request_id": "r", "task_id": "agent-1", "tier": "low", "status": "queued", "created_at": 1}


def _handler(sent):
    def handle(request):
        sent.append(json.loads(request.content) if request.content else None)
        return httpx.Response(200, json=TASK)

    return handle


def _sync(sent):
    c = Octen(api_key="k", max_retries=0)
    real = httpx.Client(
        base_url="https://api.octen.ai", transport=httpx.MockTransport(_handler(sent))
    )
    c._http_client._get_client = lambda: real  # type: ignore[method-assign]
    return c


def _async(sent):
    c = AsyncOcten(api_key="k", max_retries=0)
    c._http_client._client = httpx.AsyncClient(
        base_url="https://api.octen.ai", transport=httpx.MockTransport(_handler(sent))
    )
    return c


def _agent_schema(value):
    return {
        "type": "json_schema",
        "schema": {"type": "object", "properties": {"x": {"type": "number", "maximum": value}}},
    }


def _chat_format(value):
    return {
        "type": "json_schema",
        "json_schema": {"name": "s", "schema": {"type": "object", "enum": [1, value]}},
    }


SYNC_CALLS = {
    "search_agent.create": (
        lambda c, v: c.search_agent.create(MESSAGES, response_format=_agent_schema(v)),
        "response_format.schema.properties.x.maximum",
    ),
    "chat.create": (
        lambda c, v: c.chat.create(MESSAGES, model="m", response_format=_chat_format(v)),
        "response_format.json_schema.schema.enum[1]",
    ),
    "chat.create stream": (
        lambda c, v: c.chat.create(
            MESSAGES, model="m", stream=True, response_format=_chat_format(v)
        ),
        "response_format.json_schema.schema.enum[1]",
    ),
    "http_client.request": (
        lambda c, v: c._http_client.request("POST", "/x", json={"a": [1, {"b": v}]}),
        "a[1].b",
    ),
}


@pytest.mark.parametrize("value", [NAN, INF, -INF], ids=["nan", "inf", "-inf"])
@pytest.mark.parametrize("name", list(SYNC_CALLS))
def test_sync_request_with_non_finite_number_is_not_sent(name, value):
    call, path = SYNC_CALLS[name]
    sent = []
    with pytest.raises(OctenValidationError) as exc:
        call(_sync(sent), value)
    assert path in str(exc.value)
    assert sent == []


ASYNC_CALLS = {
    "search_agent.create": (
        lambda c, v: c.search_agent.create(MESSAGES, response_format=_agent_schema(v)),
        "response_format.schema.properties.x.maximum",
    ),
    "chat.create": (
        lambda c, v: c.chat.create(MESSAGES, model="m", response_format=_chat_format(v)),
        "response_format.json_schema.schema.enum[1]",
    ),
    "http_client.request": (
        lambda c, v: c._http_client.request("POST", "/x", json={"a": [1, {"b": v}]}),
        "a[1].b",
    ),
}


@pytest.mark.parametrize("name", list(ASYNC_CALLS))
def test_async_request_with_non_finite_number_is_not_sent(name):
    call, path = ASYNC_CALLS[name]
    sent = []

    async def run():
        await call(_async(sent), NAN)

    with pytest.raises(OctenValidationError) as exc:
        asyncio.run(run())
    assert path in str(exc.value)
    assert sent == []


def test_async_chat_stream_with_non_finite_number_is_not_sent():
    sent = []

    async def run():
        c = _async(sent)
        stream = await c.chat.create(
            MESSAGES, model="m", stream=True, response_format=_chat_format(NAN)
        )
        async for _ in stream:
            pass

    with pytest.raises(OctenValidationError) as exc:
        asyncio.run(run())
    assert "response_format.json_schema.schema.enum[1]" in str(exc.value)
    assert sent == []


def test_finite_numbers_are_sent_unchanged():
    sent = []
    _sync(sent).search_agent.create(MESSAGES, response_format=_agent_schema(1e308))
    assert sent[0]["response_format"]["schema"]["properties"]["x"]["maximum"] == 1e308
