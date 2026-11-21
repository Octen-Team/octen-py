"""Test the Web Search Premier API (/search-premier).

Request fields follow the API reference (docs.octen.ai/api-reference/search-premier),
which documents the same fields as /search plus ``result_type`` and without ``topic``.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient
from octen.models.search import (
    FullContentOptions,
    HighlightOptions,
    PremierSearchRequest,
    SearchResponse,
)

SUCCESS = {
    "code": 0,
    "msg": "success",
    "data": {
        "query": "q",
        "results": [{"title": "T", "url": "https://example.com", "highlight": "h"}],
    },
    "meta": {
        "usage": {"num_search_queries": 1, "full_content_extra_count": 0},
        "latency": 530,
        "result_type": "dynamic",
        "warning": "",
    },
}


def _sync_client():
    client = Octen(api_key="test-key")
    client._http_client = MagicMock(spec=HTTPClient)
    client.search._client = client._http_client
    client._http_client.request.return_value = SUCCESS
    return client


class TestPremierSearchRequest:
    def test_topic_is_not_a_premier_field(self):
        # The reference documents no `topic`; /search keeps it only as deprecated.
        with pytest.raises(ValidationError):
            PremierSearchRequest(query="q", topic="news")

    @pytest.mark.parametrize("value", ["standard", "dynamic"])
    def test_result_type_accepts_documented_values(self, value):
        assert PremierSearchRequest(query="q", result_type=value).result_type == value

    def test_result_type_rejects_other_values(self):
        with pytest.raises(ValidationError):
            PremierSearchRequest(query="q", result_type="fast")

    def test_result_type_omitted_unless_set(self):
        body = PremierSearchRequest(query="q").model_dump(exclude_none=True, mode="json")
        assert "result_type" not in body
        assert "topic" not in body

    def test_shares_web_search_filters(self):
        request = PremierSearchRequest(
            query="q",
            count=10,
            include_text=["a"],
            exclude_text=["b"],
            format="markdown",
            safesearch="off",
            include_images=True,
            time_range="week",
            highlight=HighlightOptions(max_tokens=300),
            full_content=FullContentOptions(enable=True),
        )
        assert request.include_text == ["a"]
        assert request.format == "markdown"
        assert request.safesearch == "off"

    def test_query_is_required(self):
        with pytest.raises(ValidationError):
            PremierSearchRequest()


class TestSearchPremierResource:
    def test_posts_to_search_premier(self):
        client = _sync_client()
        response = client.search.search_premier(
            query="q", result_type="dynamic", count=3, include_text=["a"]
        )

        kwargs = client._http_client.request.call_args.kwargs
        assert kwargs["method"] == "POST"
        assert kwargs["endpoint"] == "/search-premier"
        assert kwargs["json"]["query"] == "q"
        assert kwargs["json"]["result_type"] == "dynamic"
        assert kwargs["json"]["count"] == 3
        assert kwargs["json"]["include_text"] == ["a"]
        assert "topic" not in kwargs["json"]
        assert isinstance(response, SearchResponse)
        assert response.results[0]["url"] == "https://example.com"

    def test_invalid_count_raises_validation_error_before_sending(self):
        client = _sync_client()
        with pytest.raises(OctenValidationError):
            client.search.search_premier(query="q", count=0)
        client._http_client.request.assert_not_called()

    def test_timeout_is_forwarded(self):
        client = _sync_client()
        client.search.search_premier(query="q", timeout=7.5)
        assert client._http_client.request.call_args.kwargs["timeout"] == 7.5

    def test_web_search_body_unchanged(self):
        # Splitting the shared options must not change what /search sends.
        # Expected bodies captured from the pre-change SDK (0.12.0) on 2026-11-21.
        client = _sync_client()
        client.search.search(query="q")
        assert client._http_client.request.call_args.kwargs["json"] == {"query": "q"}
        client.search.search(query="q", topic="news")
        assert client._http_client.request.call_args.kwargs["json"] == {
            "query": "q",
            "topic": "news",
        }


class TestAsyncSearchPremier:
    @pytest.mark.asyncio
    async def test_posts_to_search_premier(self):
        client = AsyncOcten(api_key="test-key")
        http = MagicMock(spec=AsyncHTTPClient)
        http.request = AsyncMock(return_value=SUCCESS)
        client.search._client = http

        response = await client.search.search_premier(query="q", result_type="standard")

        kwargs = http.request.call_args.kwargs
        assert kwargs["endpoint"] == "/search-premier"
        assert kwargs["json"]["result_type"] == "standard"
        assert "topic" not in kwargs["json"]
        assert isinstance(response, SearchResponse)
