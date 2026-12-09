"""JSON has no NaN or infinity: every request rejects them before anything is sent."""

import asyncio
import dataclasses
import json
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, Field, field_serializer

from octen import AsyncOcten, Octen, OctenValidationError
from octen.models.search_agent import SearchAgentTask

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


ASYNC_CALLS = {name: call for name, call in SYNC_CALLS.items() if "stream" not in name}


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


@pytest.mark.parametrize("value", [1e308, 0, -0.0, True, "NaN", Decimal("1.5")])
def test_finite_values_are_sent(value):
    sent = []
    _sync(sent).search_agent.create(MESSAGES, response_format=_agent_schema(value))
    expected = json.loads(json.dumps(str(value) if isinstance(value, Decimal) else value))
    assert sent[0]["response_format"]["schema"]["properties"]["x"]["maximum"] == expected


class _Plain(BaseModel):
    """A caller's own model, which does not share the SDK's serialization config."""

    limit: Any


NESTED = {
    "plain model in search_agent schema": (
        lambda c: c.search_agent.create(MESSAGES, response_format=_agent_schema(_Plain(limit=NAN))),
        "response_format.schema.properties.x.maximum.limit",
    ),
    "plain model in chat schema": (
        lambda c: c.chat.create(
            MESSAGES, model="m", response_format=_chat_format(_Plain(limit=INF))
        ),
        "response_format.json_schema.schema.enum[1].limit",
    ),
    "Decimal NaN in search_agent schema": (
        lambda c: c.search_agent.create(MESSAGES, response_format=_agent_schema(Decimal("NaN"))),
        "response_format.schema.properties.x.maximum",
    ),
}


@pytest.mark.parametrize("name", list(NESTED))
def test_non_finite_value_json_mode_would_rewrite_is_not_sent(name):
    call, path = NESTED[name]
    sent = []
    with pytest.raises(OctenValidationError) as exc:
        call(_sync(sent))
    assert path in str(exc.value)
    assert sent == []


def test_response_models_still_dump_valid_json():
    task = SearchAgentTask.model_validate(dict(TASK, status="succeeded", extra=NAN))
    assert json.loads(task.model_dump_json())["extra"] is None


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)

    a: int


def test_values_python_mode_cannot_dump_are_still_sent():
    sent = []
    _sync(sent).search_agent.create(MESSAGES, response_format=_agent_schema({_Frozen(a=1)}))
    assert sent[0]["response_format"]["schema"]["properties"]["x"]["maximum"] == [{"a": 1}]


def test_non_finite_dict_key_is_not_sent():
    sent = []
    with pytest.raises(OctenValidationError) as exc:
        _sync(sent)._http_client.request("POST", "/x", json={"a": {NAN: 1}})
    assert "a" in str(exc.value)
    assert sent == []


def test_non_finite_value_next_to_one_python_mode_cannot_dump_is_not_sent():
    sent = []
    schema = {"type": "object", "a": {_Frozen(a=1)}, "b": Decimal("NaN")}
    with pytest.raises(OctenValidationError) as exc:
        _sync(sent).search_agent.create(
            MESSAGES, response_format={"type": "json_schema", "schema": schema}
        )
    assert "response_format.schema.b" in str(exc.value)
    assert sent == []


class _OneShot(BaseModel):
    """A caller's model whose serializer can run only once."""

    items: Any

    @field_serializer("items")
    def _drain(self, items):
        return list(items)


def test_caller_serializers_run_once():
    sent = []
    schema = {"type": "object", "enum": _OneShot(items=iter([1, 2]))}
    _sync(sent).search_agent.create(
        MESSAGES, response_format={"type": "json_schema", "schema": schema}
    )
    assert sent[0]["response_format"]["schema"]["enum"] == {"items": [1, 2]}


def test_cyclic_body_keeps_the_json_encoder_error():
    sent = []
    schema = {"type": "object"}
    schema["self"] = schema
    with pytest.raises(ValueError, match="[Cc]ircular"):
        _sync(sent).search_agent.create(
            MESSAGES, response_format={"type": "json_schema", "schema": schema}
        )
    assert sent == []


def test_cyclic_raw_body_keeps_the_json_encoder_error():
    sent = []
    body = {"a": 1}
    body["self"] = body
    with pytest.raises(ValueError, match="[Cc]ircular"):
        _sync(sent)._http_client.request("POST", "/x", json=body)
    assert sent == []


@dataclasses.dataclass
class _Point:
    limit: Any


class _Hidden(BaseModel):
    shown: int = 1
    hidden: Any = Field(None, exclude=True)


def test_non_finite_value_in_a_dataclass_is_not_sent():
    sent = []
    with pytest.raises(OctenValidationError) as exc:
        _sync(sent).search_agent.create(
            MESSAGES, response_format=_agent_schema(_Point(limit=Decimal("NaN")))
        )
    assert "response_format.schema.properties.x.maximum.limit" in str(exc.value)
    assert sent == []


def test_fields_the_dump_leaves_out_are_not_checked():
    sent = []
    _sync(sent).search_agent.create(MESSAGES, response_format=_agent_schema(_Hidden(hidden=NAN)))
    assert sent[0]["response_format"]["schema"]["properties"]["x"]["maximum"] == {"shown": 1}


def test_body_too_deep_to_check_is_not_sent():
    sent = []
    deep = [NAN]
    for _ in range(5000):
        deep = [deep]
    with pytest.raises(OctenValidationError, match="nested too deeply"):
        _sync(sent).search_agent.create(MESSAGES, response_format=_agent_schema(deep))
    assert sent == []
