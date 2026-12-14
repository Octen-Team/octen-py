"""Test the Web Search Premier API (/search-premier).

Request fields follow the API reference (docs.octen.ai/api-reference/search-premier),
which documents the same fields as /search.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenAPIError, OctenValidationError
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


ALL_PARAMS = {
    "query": "q",
    "result_type": "dynamic",
    "count": 10,
    "include_domains": ["a.com"],
    "exclude_domains": ["b.com"],
    "include_text": ["inc"],
    "exclude_text": ["exc"],
    "language": ["en"],
    "time_basis": "published",
    "time_range": "week",
    "start_time": "2026-01-01T00:00:00Z",
    "end_time": "2026-02-01T00:00:00Z",
    "highlight": HighlightOptions(enable=True, max_tokens=300),
    "format": "markdown",
    "safesearch": "off",
    "full_content": FullContentOptions(enable=True, max_tokens=1000),
    "include_images": True,
}
ALL_BODY = {
    "query": "q",
    "result_type": "dynamic",
    "count": 10,
    "include_domains": ["a.com"],
    "exclude_domains": ["b.com"],
    "include_text": ["inc"],
    "exclude_text": ["exc"],
    "language": ["en"],
    "time_basis": "published",
    "time_range": "week",
    "start_time": "2026-01-01T00:00:00Z",
    "end_time": "2026-02-01T00:00:00Z",
    "highlight": {"enable": True, "max_tokens": 300},
    "format": "markdown",
    "safesearch": "off",
    "full_content": {"enable": True, "max_tokens": 1000},
    "include_images": True,
}


def _sync_client():
    client = Octen(api_key="test-key")
    client._http_client = MagicMock(spec=HTTPClient)
    client.search._client = client._http_client
    client._http_client.request.return_value = SUCCESS
    return client


class TestPremierSearchRequest:
    def test_query_length_limit(self):
        assert len(PremierSearchRequest(query="x" * 1000).query) == 1000
        with pytest.raises(ValidationError):
            PremierSearchRequest(query="x" * 1001)

    def test_topic_is_not_a_premier_field(self):
        # The reference documents no `topic`.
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

    def test_every_parameter_reaches_the_wire(self):
        # A distinct value per field, so a dropped or swapped mapping fails.
        client = _sync_client()
        client.search.search_premier(**ALL_PARAMS)
        assert client._http_client.request.call_args.kwargs["json"] == ALL_BODY

    def test_result_type_omitted_from_body_when_unset(self):
        client = _sync_client()
        client.search.search_premier(query="q")
        assert client._http_client.request.call_args.kwargs["json"] == {"query": "q"}

    def test_response_without_meta_is_an_api_error(self):
        client = _sync_client()
        client._http_client.request.return_value = {"code": 0, "msg": "ok", "data": {}}
        with pytest.raises(OctenAPIError):
            client.search.search_premier(query="q")

    def test_meta_properties(self):
        response = _sync_client().search.search_premier(query="q")
        assert response.latency == 530
        assert response.warning == ""
        assert response.usage == {"num_search_queries": 1, "full_content_extra_count": 0}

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
        client.search.search(query="q", format="markdown")
        assert client._http_client.request.call_args.kwargs["json"] == {
            "query": "q",
            "format": "markdown",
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

    @pytest.mark.asyncio
    async def test_every_parameter_reaches_the_wire(self):
        client = AsyncOcten(api_key="test-key")
        http = MagicMock(spec=AsyncHTTPClient)
        http.request = AsyncMock(return_value=SUCCESS)
        client.search._client = http
        await client.search.search_premier(**ALL_PARAMS)
        assert http.request.call_args.kwargs["json"] == ALL_BODY

    @pytest.mark.asyncio
    async def test_invalid_count_raises_before_sending(self):
        client = AsyncOcten(api_key="test-key")
        http = MagicMock(spec=AsyncHTTPClient)
        http.request = AsyncMock(return_value=SUCCESS)
        client.search._client = http
        with pytest.raises(OctenValidationError):
            await client.search.search_premier(query="q", count=0)
        http.request.assert_not_called()
