"""Timeout precedence: per-call > explicit client timeout > endpoint default.

The chat endpoint has a longer default (60s) than everything else (30s). That
default must survive when the caller says nothing, and must not override the
caller when they do.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient
from octen.utils.constants import DEFAULT_CHAT_TIMEOUT, DEFAULT_TIMEOUT

COMPLETION = {
    "id": "c1",
    "object": "chat.completion",
    "created": 1,
    "model": "m",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "hi"}, "finish_reason": "stop"}],
}
SEARCH = {"code": 0, "msg": "success", "data": {"results": []}, "meta": {}}
EXTRACT = {"code": 0, "msg": "success", "data": {"results": []}, "meta": {}}
MESSAGES = [{"role": "user", "content": "hi"}]


def sync_client(**kwargs):
    http = MagicMock(spec=HTTPClient)
    c = Octen(api_key="test-key", **kwargs)
    c._http_client = http
    for name in ("search", "chat", "extract", "embedding"):
        getattr(c, name)._client = http
    return c, http


def async_client(**kwargs):
    http = MagicMock(spec=AsyncHTTPClient)
    http.request = AsyncMock()
    c = AsyncOcten(api_key="test-key", **kwargs)
    c._http_client = http
    for name in ("search", "chat", "extract", "embedding"):
        getattr(c, name)._client = http
    return c, http


class TestChatTimeoutPrecedence:
    def test_no_timeout_anywhere_uses_the_chat_default(self):
        c, http = sync_client()
        http.request.return_value = COMPLETION
        c.chat.create(messages=MESSAGES, model="m")
        assert http.request.call_args.kwargs["timeout"] == DEFAULT_CHAT_TIMEOUT

    def test_explicit_client_timeout_wins_over_the_chat_default(self):
        c, http = sync_client(timeout=0.15)
        http.request.return_value = COMPLETION
        c.chat.create(messages=MESSAGES, model="m")
        assert http.request.call_args.kwargs["timeout"] == 0.15

    def test_per_call_timeout_wins_over_the_client_timeout(self):
        c, http = sync_client(timeout=0.15)
        http.request.return_value = COMPLETION
        c.chat.create(messages=MESSAGES, model="m", timeout=0.05)
        assert http.request.call_args.kwargs["timeout"] == 0.05

    def test_non_chat_requests_keep_the_ordinary_default(self):
        c, http = sync_client()
        http.request.return_value = SEARCH
        c.search.search(query="hi")
        assert http.request.call_args.kwargs["timeout"] is None
        assert c._http_client is http

    def test_the_http_client_carries_the_ordinary_default(self):
        c = Octen(api_key="test-key")
        assert c._http_client.timeout == DEFAULT_TIMEOUT
        c.close()

    def test_an_explicit_client_timeout_reaches_the_http_client(self):
        c = Octen(api_key="test-key", timeout=0.15)
        assert c._http_client.timeout == 0.15
        c.close()

    @pytest.mark.asyncio
    async def test_async_no_timeout_anywhere_uses_the_chat_default(self):
        c, http = async_client()
        http.request.return_value = COMPLETION
        await c.chat.create(messages=MESSAGES, model="m")
        assert http.request.call_args.kwargs["timeout"] == DEFAULT_CHAT_TIMEOUT

    @pytest.mark.asyncio
    async def test_async_explicit_client_timeout_wins_over_the_chat_default(self):
        c, http = async_client(timeout=0.15)
        http.request.return_value = COMPLETION
        await c.chat.create(messages=MESSAGES, model="m")
        assert http.request.call_args.kwargs["timeout"] == 0.15

    @pytest.mark.asyncio
    async def test_async_per_call_timeout_wins(self):
        c, http = async_client(timeout=0.15)
        http.request.return_value = COMPLETION
        await c.chat.create(messages=MESSAGES, model="m", timeout=0.05)
        assert http.request.call_args.kwargs["timeout"] == 0.05

    @pytest.mark.asyncio
    async def test_async_http_client_timeouts(self):
        assert AsyncOcten(api_key="test-key")._http_client.timeout == DEFAULT_TIMEOUT
        assert AsyncOcten(api_key="test-key", timeout=0.15)._http_client.timeout == 0.15


class TestExtractTimeoutIsARequestBodyField:
    """`extract(timeout=...)` is the API's per-URL fetch budget, 1-60 seconds.

    It is a field of the request body, not the SDK's HTTP deadline, and the
    published range stays 1-60 whatever the server does with out-of-range
    values.
    """

    @pytest.mark.parametrize("value", [1, 60])
    def test_boundary_values_are_forwarded_in_the_body(self, value):
        c, http = sync_client()
        http.request.return_value = EXTRACT
        c.extract.extract(urls=["https://a.com"], timeout=value)
        assert http.request.call_args.kwargs["json"]["timeout"] == value

    @pytest.mark.parametrize("value", [-1, 0, 61, 3600])
    def test_out_of_range_values_fail_before_the_request(self, value):
        c, http = sync_client()
        with pytest.raises(OctenValidationError):
            c.extract.extract(urls=["https://a.com"], timeout=value)
        http.request.assert_not_called()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("value", [1, 60])
    async def test_async_boundary_values_are_forwarded(self, value):
        c, http = async_client()
        http.request.return_value = EXTRACT
        await c.extract.extract(urls=["https://a.com"], timeout=value)
        assert http.request.call_args.kwargs["json"]["timeout"] == value

    @pytest.mark.asyncio
    @pytest.mark.parametrize("value", [-1, 0, 61, 3600])
    async def test_async_out_of_range_values_fail_before_the_request(self, value):
        c, http = async_client()
        with pytest.raises(OctenValidationError):
            await c.extract.extract(urls=["https://a.com"], timeout=value)
        http.request.assert_not_called()

    def test_max_age_seconds_zero_is_still_allowed(self):
        c, http = sync_client()
        http.request.return_value = EXTRACT
        c.extract.extract(urls=["https://a.com"], max_age_seconds=0)
        assert http.request.call_args.kwargs["json"]["max_age_seconds"] == 0
