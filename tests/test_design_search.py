"""Test the Design Search API (/design-search).

Fields follow the API reference (docs.octen.ai/api-reference/design-search).
The response sample mirrors a live call made on 2026-11-21.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient
from octen.models.design_search import (
    DesignImageOptions,
    DesignSearchRequest,
    DesignSearchResponse,
    DesignSnippetOptions,
    DesignWebSearchOptions,
)
from octen.models.search import FullContentOptions, HighlightOptions

SUCCESS = {
    "code": 0,
    "msg": "success",
    "request_id": "req-1",
    "data": {
        "query": "minimalist landing page hero section",
        "images": [
            {
                "type": "web_section",
                "title": "Hero",
                "description": "A centered headline over a gradient.",
                "url": "https://img.example.com/1.png",
                "thumbnail": "https://img.example.com/1-thumb.png",
                "source_page": "https://example.com",
                "width": 1440,
                "height": 900,
                "group": {
                    "group_id": "g-1",
                    "type": "web_page",
                    "name": "Example",
                    "position": 1,
                    "total": 6,
                },
                "design_facts": {"colors": ["#111111"]},
                "snippet": {"format": "html", "code": "<section></section>"},
            }
        ],
        "results": [{"title": "T", "url": "https://example.com", "highlight": "h"}],
        "specs": [],
    },
    "meta": {"usage": {"num_search_queries": 1}, "latency": 235},
}


def _sync_client():
    client = Octen(api_key="test-key")
    http = MagicMock(spec=HTTPClient)
    http.request.return_value = SUCCESS
    client.design_search._client = http
    return client, http


class TestDesignSearchRequest:
    def test_query_only_sends_only_query(self):
        body = DesignSearchRequest(query="q").model_dump(exclude_none=True, mode="json")
        assert body == {"query": "q"}

    def test_query_or_group_id_is_required(self):
        # "query: Optional when images.group_id is set" — so one of them must be there.
        with pytest.raises(ValidationError):
            DesignSearchRequest()
        with pytest.raises(ValidationError):
            DesignSearchRequest(images=DesignImageOptions(count=3))

    def test_group_id_alone_is_enough(self):
        request = DesignSearchRequest(images=DesignImageOptions(group_id="g-1"))
        assert request.query is None
        assert request.images.group_id == "g-1"

    @pytest.mark.parametrize("count", [0, 101])
    def test_image_count_bounds(self, count):
        with pytest.raises(ValidationError):
            DesignImageOptions(count=count)

    @pytest.mark.parametrize("count", [0, 101])
    def test_web_count_bounds(self, count):
        with pytest.raises(ValidationError):
            DesignWebSearchOptions(count=count)

    @pytest.mark.parametrize("max_tokens", [99, 100001])
    def test_snippet_max_tokens_bounds(self, max_tokens):
        with pytest.raises(ValidationError):
            DesignSnippetOptions(max_tokens=max_tokens)

    def test_web_time_filters_are_validated(self):
        with pytest.raises(ValidationError):
            DesignWebSearchOptions(time_range="hour")
        with pytest.raises(ValidationError):
            DesignWebSearchOptions(time_basis="indexed")

    def test_unknown_fields_are_rejected(self):
        with pytest.raises(ValidationError):
            DesignImageOptions(counts=3)
        with pytest.raises(ValidationError):
            DesignWebSearchOptions(include_text=["a"])  # a /search filter, not documented here

    def test_nested_options_serialize_without_unset_fields(self):
        request = DesignSearchRequest(
            query="q",
            images=DesignImageOptions(count=3, snippet=DesignSnippetOptions(enable=False)),
            web_search=DesignWebSearchOptions(
                enable=True,
                count=2,
                highlight=HighlightOptions(max_tokens=300),
                full_content=FullContentOptions(enable=True, max_tokens=1000),
                include_domains=["dribbble.com"],
                language=["en"],
                time_range="month",
            ),
        )
        body = request.model_dump(exclude_none=True, mode="json")
        assert body["images"] == {"count": 3, "snippet": {"enable": False}}
        assert body["web_search"]["count"] == 2
        assert body["web_search"]["highlight"] == {"enable": True, "max_tokens": 300}
        assert body["web_search"]["full_content"] == {"enable": True, "max_tokens": 1000}
        assert body["web_search"]["include_domains"] == ["dribbble.com"]


class TestDesignSearchResponse:
    def test_properties(self):
        response = DesignSearchResponse(**SUCCESS)
        assert response.query == "minimalist landing page hero section"
        assert response.images[0]["group"]["group_id"] == "g-1"
        assert response.results[0]["url"] == "https://example.com"
        assert response.usage == {"num_search_queries": 1}
        assert response.latency == 235
        assert response.warning is None
        assert response.request_id == "req-1"

    def test_missing_lists_default_to_empty(self):
        response = DesignSearchResponse(code=0, msg="success", data={"query": "q"}, meta={})
        assert response.images == []
        assert response.results == []

    def test_undocumented_fields_stay_reachable_on_data(self):
        assert DesignSearchResponse(**SUCCESS).data["specs"] == []


class TestDesignSearchResource:
    def test_posts_to_design_search(self):
        client, http = _sync_client()
        response = client.design_search.search(
            query="q",
            images=DesignImageOptions(count=3),
            web_search=DesignWebSearchOptions(enable=False),
        )

        kwargs = http.request.call_args.kwargs
        assert kwargs["method"] == "POST"
        assert kwargs["endpoint"] == "/design-search"
        assert kwargs["json"] == {
            "query": "q",
            "images": {"count": 3},
            "web_search": {"enable": False},
        }
        assert isinstance(response, DesignSearchResponse)
        assert response.images[0]["type"] == "web_section"

    def test_group_id_lookup_without_query(self):
        client, http = _sync_client()
        client.design_search.search(images=DesignImageOptions(group_id="g-1"))
        assert http.request.call_args.kwargs["json"] == {"images": {"group_id": "g-1"}}

    def test_missing_query_raises_validation_error_before_sending(self):
        client, http = _sync_client()
        with pytest.raises(OctenValidationError):
            client.design_search.search()
        http.request.assert_not_called()

    def test_timeout_is_forwarded(self):
        client, http = _sync_client()
        client.design_search.search(query="q", timeout=9.0)
        assert http.request.call_args.kwargs["timeout"] == 9.0


class TestAsyncDesignSearch:
    @pytest.mark.asyncio
    async def test_posts_to_design_search(self):
        client = AsyncOcten(api_key="test-key")
        http = MagicMock(spec=AsyncHTTPClient)
        http.request = AsyncMock(return_value=SUCCESS)
        client.design_search._client = http

        response = await client.design_search.search(query="q")

        kwargs = http.request.call_args.kwargs
        assert kwargs["endpoint"] == "/design-search"
        assert kwargs["json"] == {"query": "q"}
        assert isinstance(response, DesignSearchResponse)
        assert response.results[0]["title"] == "T"
