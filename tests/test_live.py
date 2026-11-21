"""Live calls against the real API. Billed as usual.

Skipped unless OCTEN_LIVE=1 and OCTEN_API_KEY are set. Every non-streaming
resource goes through the retry path this release changed, so each one is
called once with retry_after_send=False; web search is also called with the
default. The timeout cases send real requests that the client gives up on.
"""

import os
import time

import pytest

from octen import (
    AsyncOcten,
    ChatMessage,
    DesignImageOptions,
    DesignWebSearchOptions,
    FullContentOptions,
    Octen,
)
from octen.core.exceptions import OctenAuthenticationError, OctenTimeoutError

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("OCTEN_LIVE") != "1" or not os.environ.get("OCTEN_API_KEY"),
        reason="set OCTEN_LIVE=1 and OCTEN_API_KEY to run live tests",
    ),
]


@pytest.fixture
def client():
    c = Octen(retry_after_send=False)
    yield c
    c.close()


def _count_requests(c):
    """Wrap the transport so the test sees how many requests went out."""
    calls = {"n": 0, "t": []}
    real_get = c._http_client._get_client

    def get_client():
        inner = real_get()

        class Counting:
            def request(self, *args, **kwargs):
                calls["n"] += 1
                calls["t"].append(time.time())
                return inner.request(*args, **kwargs)

        return Counting()

    c._http_client._get_client = get_client
    return calls


def test_search_default_switch():
    c = Octen()
    try:
        r = c.search.search(query="Octen search API", count=1)
        assert r.request_id
    finally:
        c.close()


def test_search(client):
    assert client.search.search(query="Octen search API", count=1).request_id


def test_search_premier(client):
    r = client.search.search_premier(query="Octen search API", count=2, result_type="dynamic")
    assert r.request_id
    assert r.results
    assert r.meta.get("result_type") == "dynamic"


def test_design_search(client):
    r = client.design_search.search(
        "SaaS landing page hero section",
        images=DesignImageOptions(count=2),
        web_search=DesignWebSearchOptions(count=1),
    )
    assert r.request_id
    assert r.images and r.images[0]["url"]
    assert r.results
    # Page sections come back grouped by page; this query returned groups on 2026-11-21.
    group_id = next(i["group"]["group_id"] for i in r.images if i.get("group"))
    group = client.design_search.search(images=DesignImageOptions(group_id=group_id, count=2))
    assert [i["group"]["position"] for i in group.images] == [1, 2]


def test_search_premier_filters_take_effect(client):
    r = client.search.search_premier(
        query="EU AI Act guidance",
        count=3,
        include_domains=["europa.eu"],
        language=["en"],
        time_range="year",
        full_content=FullContentOptions(enable=True, max_tokens=300),
        format="markdown",
    )
    assert r.results
    assert all(x["url"].split("/")[2].endswith("europa.eu") for x in r.results)
    assert all(x.get("full_content") for x in r.results)


def test_design_search_options_take_effect(client):
    r = client.design_search.search(
        "SaaS pricing page",
        images={"count": 2, "design_facts": False, "snippet": {"enable": False}},
        web_search={"count": 2, "include_domains": ["stripe.com"]},
    )
    assert r.images
    assert not any("design_facts" in i or "snippet" in i for i in r.images)
    assert r.results
    assert all(x["url"].split("/")[2].endswith("stripe.com") for x in r.results)

    off = client.design_search.search(
        "SaaS pricing page", images={"enable": False}, web_search={"enable": False}
    )
    assert off.images == [] and off.results == []


@pytest.mark.asyncio
async def test_async_search_premier_and_design_search():
    async with AsyncOcten(retry_after_send=False) as c:
        r = await c.search.search_premier(query="Octen search API", result_type="dynamic", count=3)
        assert r.results
        assert r.meta.get("result_type") == "dynamic"

        d = await c.design_search.search("startup pitch deck slide", images={"count": 1})
        group_id = d.images[0]["group"]["group_id"]
        group = await c.design_search.search(images={"group_id": group_id, "count": 2})
        assert [i["group"]["position"] for i in group.images] == [1, 2]


def test_broad_search(client):
    assert client.search.broad_search(query="AI search APIs compared", max_queries=2).request_id


def test_news_search(client):
    assert client.search.news_search(query="AI", count=1).request_id


def test_business_search(client):
    assert client.search.business_search(query="Nvidia", count=1).request_id


def test_pulse_search(client):
    assert client.search.pulse_search(query="python docs").request_id


def test_place_search(client):
    r = client.place_search.search("coffee", latitude=35.6812, longitude=139.7671, radius=1000)
    assert r.request_id


def test_extract(client):
    r = client.extract.extract(urls=["https://example.com"], format="markdown")
    assert r is not None


def test_embedding(client):
    r = client.embedding.create(input=["hello"], model="octen-embedding-0.6b")
    assert r.get_first_embedding()


def test_vl_embedding(client):
    r = client.vl_embedding.create(model="octen-vl-embedding", contents=[{"text": "a cat"}])
    assert r is not None


def test_image_search(client):
    assert client.image_search.search(query="golden retriever", count=1) is not None


def test_chat_non_streaming(client):
    r = client.chat.create(
        model="openai/gpt-5.4",
        messages=[ChatMessage(role="user", content="Reply with the single word: ok")],
    )
    assert r is not None


def test_bad_key_is_not_retried():
    c = Octen(api_key="octen-invalid-key-for-live-test", retry_after_send=False)
    calls = _count_requests(c)
    try:
        with pytest.raises(OctenAuthenticationError):
            c.search.search(query="x", count=1)
    finally:
        c.close()
    assert calls["n"] == 1


def test_read_timeout_after_send_is_not_retried(client):
    calls = _count_requests(client)
    with pytest.raises(OctenTimeoutError) as excinfo:
        client.search.broad_search(
            query="history of web search engines", max_queries=10, timeout=0.5
        )
    assert excinfo.value.request_sent is True
    assert calls["n"] == 1
    print("\nLIVE-TIMEOUT off: requests at", calls["t"])


def test_read_timeout_after_send_default_retries():
    # By design this sends 4 billed requests: it proves the default still
    # retries after send, the exact behaviour retry_after_send=False avoids.
    c = Octen(max_retries=3)
    calls = _count_requests(c)
    try:
        with pytest.raises(OctenTimeoutError):
            c.search.broad_search(
                query="history of web search engines", max_queries=10, timeout=0.5
            )
    finally:
        c.close()
    assert calls["n"] == 4
    print("\nLIVE-TIMEOUT default: requests at", calls["t"])
