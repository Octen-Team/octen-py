"""The async client sends the same request bytes as the sync one, whose bodies other tests pin."""

import asyncio
import json

import httpx
import pytest

from octen import AsyncOcten, Octen
from octen.core.streaming import Stream
from octen.models.chat import (
    JSONSchema,
    OctenBroadSearchTool,
    OctenBroadSearchToolParameters,
    ResponseFormat,
)
from octen.utils.constants import VL_EMBEDDING_MODELS

MESSAGES = [{"role": "user", "content": "q"}]
SCHEMA = {"type": "object", "properties": {"a": {"type": "number", "maximum": 1.5}}}



def _broad_tool(max_queries=None):
    params = {} if max_queries is None else {"max_queries": max_queries}
    return OctenBroadSearchTool(parameters=OctenBroadSearchToolParameters(**params))


CALLS = {
    "chat": lambda c: c.chat.create(
        MESSAGES,
        model="m",
        temperature=0.5,
        stop=["a"],
        response_format=ResponseFormat(
            type="json_schema", json_schema=JSONSchema(name="s", schema=SCHEMA)
        ),
    ),
    "chat stream": lambda c: c.chat.create(
        MESSAGES,
        model="m",
        stream=True,
        response_format={"type": "json_schema", "json_schema": {"name": "s", "schema": SCHEMA}},
    ),
    "premier": lambda c: c.search.search_premier("q", count=2, language=["en"]),
    "business": lambda c: c.search.business_search("q", count=2),
    "vl embedding": lambda c: c.vl_embedding.create(
        list(VL_EMBEDDING_MODELS.values())[0],
        [{"text": "t"}, {"image": "http://x/i.png"}],
        enable_fusion=True,
    ),
    "image": lambda c: c.image_search.search("q", count=2, safesearch="strict"),
    "video": lambda c: c.video_search.search("q", count=2, time_range="week"),
    "extract html {}": lambda c: c.extract.extract(["https://a.com"], include_html={}),
    "extract html raw": lambda c: c.extract.extract(
        ["https://a.com"], include_links={}, include_html={"type": "raw"}
    ),
    "extract brand": lambda c: c.extract.extract(
        ["https://a.com"], include_html={"type": "sanitized"}, include_brand={}
    ),
    "place options": lambda c: c.place_search.search(
        "coffee",
        latitude=35.6812,
        longitude=139.7671,
        places={"count": 3, "mode": "lite", "sort": "distance"},
    ),
    "broad": lambda c: c.search.broad_search("q"),
    "chat broad tool": lambda c: c.chat.create(MESSAGES, model="m", tools=[_broad_tool()]),
    "chat broad tool 5": lambda c: c.chat.create(MESSAGES, model="m", tools=[_broad_tool(5)]),
    "chat broad dict": lambda c: c.chat.create(
        MESSAGES, model="m", tools=[{"type": "octen_broad_search", "parameters": {"count": 3}}]
    ),
    "chat broad dict {}": lambda c: c.chat.create(
        MESSAGES, model="m", tools=[{"type": "octen_broad_search", "parameters": {}}]
    ),
    "chat broad dict 5": lambda c: c.chat.create(
        MESSAGES,
        model="m",
        tools=[{"type": "octen_broad_search", "parameters": {"max_queries": 5}}],
    ),
}


def _handler(sent):
    def handle(request):
        sent.append((request.method, request.url.path, request.content))
        return httpx.Response(200, json={})

    return handle


def _sync_bodies(call):
    sent = []
    c = Octen(api_key="k", max_retries=0)
    real = httpx.Client(
        base_url="https://api.octen.ai", transport=httpx.MockTransport(_handler(sent))
    )
    c._http_client._get_client = lambda: real  # type: ignore[method-assign]
    try:
        result = call(c)
        if isinstance(result, Stream):
            for _ in result:
                pass
    except Exception:  # The empty stub response fails to parse; only the request matters here.
        pass
    return sent


def _async_bodies(call):
    sent = []
    c = AsyncOcten(api_key="k", max_retries=0)
    c._http_client._client = httpx.AsyncClient(
        base_url="https://api.octen.ai", transport=httpx.MockTransport(_handler(sent))
    )

    async def run():
        result = await call(c)
        if hasattr(result, "__aiter__"):
            async for _ in result:
                pass

    try:
        asyncio.run(run())
    except Exception:  # The empty stub response fails to parse; only the request matters here.
        pass
    return sent


# include_html and include_brand bodies: docs.octen.ai/api-reference/extract. {} means type raw for
# include_html; include_brand has no fields.
@pytest.mark.parametrize(
    "name, body",
    [
        ("extract html {}", {"urls": ["https://a.com"], "include_html": {}}),
        (
            "extract html raw",
            {"urls": ["https://a.com"], "include_links": {}, "include_html": {"type": "raw"}},
        ),
        (
            "extract brand",
            {"urls": ["https://a.com"], "include_html": {"type": "sanitized"}, "include_brand": {}},
        ),
    ],
)
def test_extract_option_bytes(name, body):
    sent = _sync_bodies(CALLS[name])
    assert [(m, p) for m, p, _ in sent] == [("POST", "/extract")]
    assert json.loads(sent[0][2]) == body


# An unset max_queries stays out of the body, so the API default applies.
@pytest.mark.parametrize(
    "name, parameters",
    [
        ("chat broad tool", {}),
        ("chat broad tool 5", {"max_queries": 5}),
        ("chat broad dict", {"count": 3}),
        ("chat broad dict {}", {}),
        ("chat broad dict 5", {"max_queries": 5}),
    ],
)
def test_broad_search_tool_sends_only_the_parameters_set(name, parameters):
    sent = _sync_bodies(CALLS[name])
    assert len(sent) == 1
    assert json.loads(sent[0][2])["tools"] == [
        {"type": "octen_broad_search", "parameters": parameters}
    ]


def test_broad_search_sends_only_the_query():
    sent = _sync_bodies(CALLS["broad"])
    assert [(m, p) for m, p, _ in sent] == [("POST", "/broad-search")]
    assert json.loads(sent[0][2]) == {"query": "q"}


def test_requests_ask_for_gzip():
    # HTML responses are large; the API reference asks clients to send Accept-Encoding: gzip.
    headers = []
    c = Octen(api_key="k", max_retries=0)
    # Keep the client the SDK builds (its default headers) and swap only the transport.
    sdk_client = c._http_client._get_client()
    sdk_client._mounts = {}
    sdk_client._transport = httpx.MockTransport(
        lambda r: headers.append(r.headers) or httpx.Response(200, json={})
    )
    try:
        c.extract.extract(["https://a.com"], include_html={})
    except Exception:  # The empty stub response fails to parse; only the request matters here.
        pass
    assert len(headers) == 1 and headers[0].get("user-agent", "").startswith("octen")
    assert "gzip" in headers[0].get("accept-encoding", "")


@pytest.mark.parametrize("name", list(CALLS))
def test_async_sends_the_same_body_as_sync(name):
    sync_sent = _sync_bodies(CALLS[name])
    assert len(sync_sent) == 1 and sync_sent[0][2]
    assert _async_bodies(CALLS[name]) == sync_sent
