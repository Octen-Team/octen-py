"""Search Agent resource. Responses are production samples recorded 2026-12-08 in tests/data/search_agent."""

import asyncio
import json
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

from octen import AsyncOcten, Octen, OctenValidationError
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenAPIError, OctenTimeoutError
from octen.core.http_client import HTTPClient
from octen.models.search_agent import SearchAgentResponse, SearchAgentTask
from octen.resources.search_agent import SearchAgentResource

DATA = Path(__file__).parent / "data" / "search_agent"
MESSAGES = [{"role": "user", "content": "Who won the 2025 Nobel Prize in Physics?"}]


def sample(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


def body(name):
    return sample(name)["body"]


@pytest.fixture
def http():
    m = MagicMock(spec=HTTPClient)
    m.request.return_value = body("submit")
    return m


@pytest.fixture
def agent(http):
    return SearchAgentResource(http)


def sent(http):
    return http.request.call_args.kwargs


def _real(handler, retries=3):
    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=retries)
    real = httpx.Client(base_url="https://api.octen.ai", transport=httpx.MockTransport(handler))
    c._get_client = lambda: real  # type: ignore[method-assign]
    return c


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("octen.core.retry.time.sleep", lambda s: None)


# --- request shapes ------------------------------------------------------------


def test_create_sends_messages_only_when_nothing_else_is_set(agent, http):
    r = agent.create(MESSAGES)
    k = sent(http)
    assert (k["method"], k["endpoint"], k["idempotent"]) == ("POST", "/v1/agent", False)
    assert k["json"] == {"messages": MESSAGES}
    assert isinstance(r, SearchAgentResponse)
    assert r.task_id == "agent-fc6032b5ab2fe15ba9416fec0647f732"
    assert (r.tier, r.status, r.created_at) == ("low", "queued", 1796729385)


def test_create_sends_every_field_that_is_set(agent, http):
    fmt = {"type": "json_schema", "schema": {"type": "object", "properties": {"a": {"type": "string"}}}}
    blocks = [{"role": "user", "content": [{"type": "text", "text": "hi"}]}]
    agent.create(blocks, tier="high", response_format=fmt, previous_task_id="agent-1")
    assert sent(http)["json"] == {"messages": blocks, "tier": "high", "response_format": fmt,
                                  "previous_task_id": "agent-1"}


@pytest.mark.parametrize("kwargs,match", [
    ({"messages": []}, "messages"),
    ({"messages": MESSAGES, "tier": "max"}, "tier"),
    ({"messages": [{"role": "tool", "content": "x"}]}, "role"),
    ({"messages": [{"role": "user"}]}, "content"),
    ({"messages": [{"role": "user", "content": 5}]}, "content"),
    ({"messages": [{"role": "user", "content": [{"type": "image"}]}]}, "content"),
])
def test_create_checks_what_the_api_reference_states(agent, http, kwargs, match):
    with pytest.raises(OctenValidationError, match=match):
        agent.create(**kwargs)
    http.request.assert_not_called()


@pytest.mark.parametrize("fmt", [
    {"type": "json_schema"},
    {"type": "json_schema", "schema": {"type": "array", "items": {"type": "string"}}},
    {"type": "json_schema", "schema": {"properties": {"a": {"type": "string"}}}},
])
def test_json_schema_format_needs_an_object_schema(agent, http, fmt):
    # API reference, SearchAgentResponseFormat.schema: required for json_schema; top-level type must be object.
    with pytest.raises(OctenValidationError, match="schema"):
        agent.create(MESSAGES, response_format=fmt)
    http.request.assert_not_called()


def test_schema_values_that_are_not_json_are_a_validation_error(agent, http):
    fmt = {"type": "json_schema", "schema": {"type": "object", "default": object()}}
    with pytest.raises(OctenValidationError):
        agent.create(MESSAGES, response_format=fmt)
    http.request.assert_not_called()


def test_get_reads_the_task(agent, http):
    http.request.return_value = body("get_running")
    r = agent.get("agent-fc6032b5ab2fe15ba9416fec0647f732")
    k = sent(http)
    assert (k["method"], k["endpoint"]) == ("GET", "/v1/agent/agent-fc6032b5ab2fe15ba9416fec0647f732")
    assert k.get("json") is None and k["idempotent"] is True
    assert isinstance(r, SearchAgentTask) and r.status == "queued" and r.choices is None


@pytest.mark.parametrize("task_id", ["", "  ", ".", ".."])
def test_get_refuses_an_unusable_id_before_sending(agent, http, task_id):
    with pytest.raises(OctenValidationError, match="task_id"):
        agent.get(task_id)
    http.request.assert_not_called()


def test_get_escapes_the_id_on_the_wire():
    seen = []

    def handler(request):
        seen.append(request.url.raw_path.decode())
        return httpx.Response(200, json=body("get_running"))

    SearchAgentResource(_real(handler, 0)).get("a/b c")
    assert seen == ["/v1/agent/a%2Fb%20c"]


# --- retries -------------------------------------------------------------------


def _counting(outcomes):
    calls = []

    def handler(request):
        calls.append(request.method)
        out = outcomes.pop(0)
        if callable(out):
            raise out(request)
        return out

    return calls, handler


def test_create_is_not_retried_after_a_5xx():
    calls, handler = _counting([httpx.Response(503, json={"code": 503, "msg": "busy"}), httpx.Response(200, json=body("submit"))])
    with pytest.raises(OctenAPIError):
        SearchAgentResource(_real(handler)).create(MESSAGES)
    assert calls == ["POST"]


def test_create_is_not_retried_after_a_read_timeout():
    calls, handler = _counting([lambda r: httpx.ReadTimeout("read", request=r), httpx.Response(200, json=body("submit"))])
    with pytest.raises(OctenTimeoutError):
        SearchAgentResource(_real(handler)).create(MESSAGES)
    assert calls == ["POST"]


def test_create_is_retried_after_a_429():
    calls, handler = _counting([httpx.Response(429, json={"code": 429, "msg": "slow"}, headers={"Retry-After": "0"}),
                                httpx.Response(200, json=body("submit"))])
    assert SearchAgentResource(_real(handler)).create(MESSAGES).status == "queued"
    assert calls == ["POST", "POST"]


def test_get_is_retried_after_a_5xx():
    calls, handler = _counting([httpx.Response(503, json={"code": 503, "msg": "busy"}), httpx.Response(200, json=body("get_running"))])
    assert SearchAgentResource(_real(handler)).get("agent-1").status == "queued"
    assert calls == ["GET", "GET"]


# --- responses -----------------------------------------------------------------


def test_succeeded_task_parses(agent, http):
    http.request.return_value = body("get_succeeded")
    r = agent.get("agent-fc6032b5ab2fe15ba9416fec0647f732")
    assert (r.status, r.stop_reason, r.previous_task_id) == ("succeeded", "schema_satisfied", None)
    assert (r.meta.billed_tier, r.meta.cost, r.meta.latency) == ("low", 0.05, 7682)
    msg = r.choices[0].message
    assert msg.role == "assistant" and msg.content.startswith("**The 2025 Nobel Prize in Physics")
    cite = msg.annotations[0]
    assert cite.type == "url_citation"
    assert cite.url_citation.url == "https://www.nobelprize.org/prizes/physics/2025/press-release/"
    assert (cite.url_citation.start_index, cite.url_citation.end_index) == (216, 220)
    assert r.completed_at and r.completed_at >= r.created_at


def test_json_answer_is_the_raw_string(agent, http):
    raw = body("get_json")
    http.request.return_value = raw
    content = agent.get("agent-0304a34828693eb35d482277f3b814f3").choices[0].message.content
    assert content == raw["choices"][0]["message"]["content"]
    assert json.loads(content)["laureates"][0]["name"] == "John Clarke"


def test_values_the_reference_does_not_list_still_parse(agent, http):
    raw = dict(body("get_running"), status="paused", tier="ultra", stop_reason="new_reason", extra={"x": 1})
    raw["error"] = {"code": "AGENT_NEW", "message": "m"}
    http.request.return_value = raw
    r = agent.get("agent-1")
    assert (r.status, r.tier, r.stop_reason, r.error.code) == ("paused", "ultra", "new_reason", "AGENT_NEW")


def test_unknown_task_is_a_404_api_error():
    sample404 = sample("get_404")
    handler = lambda r: httpx.Response(sample404["http_status"], json=sample404["body"])  # noqa: E731
    with pytest.raises(OctenAPIError) as info:
        SearchAgentResource(_real(handler, 0)).get("agent-00000000000000000000000000000000")
    assert info.value.status_code == 404
    assert "Task not found or expired." in str(info.value)


# --- clients -------------------------------------------------------------------


def test_clients_expose_the_resource():
    assert isinstance(Octen(api_key="k").search_agent, SearchAgentResource)
    assert isinstance(AsyncOcten(api_key="k").search_agent, SearchAgentResource)


def test_async_client_sends_the_same_requests():
    seen = []

    async def handler(request):
        seen.append((request.method, request.url.raw_path.decode(), request.content))
        name = "submit" if request.method == "POST" else "get_running"
        return httpx.Response(200, json=body(name))

    async def run():
        c = AsyncHTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
        c._client = httpx.AsyncClient(base_url="https://api.octen.ai", transport=httpx.MockTransport(handler))
        res = AsyncOcten(api_key="k").search_agent
        res._client = c
        created = await res.create(MESSAGES, tier="low")
        task = await res.get("a/b c")
        with pytest.raises(OctenValidationError):
            await res.get("..")
        await c._client.aclose()
        return created, task

    created, task = asyncio.run(run())
    assert created.status == "queued" and task.status == "queued"
    assert seen[0][:2] == ("POST", "/v1/agent")
    assert json.loads(seen[0][2]) == {"messages": MESSAGES, "tier": "low"}
    assert seen[1][:2] == ("GET", "/v1/agent/a%2Fb%20c")
    assert len(seen) == 2
