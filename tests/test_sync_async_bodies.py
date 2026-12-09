"""The async client sends the same request bytes as the sync one, whose bodies other tests pin."""

import asyncio

import httpx
import pytest

from octen import AsyncOcten, Octen
from octen.core.streaming import Stream
from octen.models.chat import JSONSchema, ResponseFormat
from octen.utils.constants import VL_EMBEDDING_MODELS

MESSAGES = [{"role": "user", "content": "q"}]
SCHEMA = {"type": "object", "properties": {"a": {"type": "number", "maximum": 1.5}}}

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


@pytest.mark.parametrize("name", list(CALLS))
def test_async_sends_the_same_body_as_sync(name):
    sync_sent = _sync_bodies(CALLS[name])
    assert len(sync_sent) == 1 and sync_sent[0][2]
    assert _async_bodies(CALLS[name]) == sync_sent
