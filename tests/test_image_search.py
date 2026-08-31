"""Unit tests for the Image Search resource and models (invite-only beta)"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from pydantic import ValidationError

from octen import Octen, AsyncOcten
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient
from octen.core.async_http_client import AsyncHTTPClient
from octen.models import (
    HtmlSnippetOptions,
    ImageSearchInput,
    ImageSearchRequest,
    ImageSearchResponse,
)


# -- Fixtures ------------------------------------------------------------------

@pytest.fixture
def mock_http_client():
    """Mock HTTPClient with spec to catch interface drift."""
    return MagicMock(spec=HTTPClient)


@pytest.fixture
def mock_async_http_client():
    """Mock AsyncHTTPClient with spec; request is an AsyncMock."""
    m = MagicMock(spec=AsyncHTTPClient)
    m.request = AsyncMock()
    return m


@pytest.fixture
def sample_image_response():
    """A valid image-search response payload (with code/msg/meta)."""
    return {
        "code": 0,
        "msg": "success",
        "data": {
            "results": [
                {
                    "title": "Golden Retriever",
                    "url": "https://example.com/dog.jpg",
                    "source_page": "https://example.com/dogs",
                    "description": "A golden retriever puppy",
                    "width": 1200,
                    "height": 800,
                    "thumbnail": "https://example.com/dog_thumb.jpg",
                    "time_published": "2023-01-01T00:00:00Z",
                    "time_last_crawled": "2024-05-01T00:00:00Z",
                    "summary": "A cute puppy",
                    "html_snippet": "<img src='...'>",
                }
            ]
        },
        "meta": {
            "usage": {"num_search_queries": 1},
            "latency": 320,
            "warning": "",
        },
    }


@pytest.fixture
def tolerant_image_response():
    """A success envelope that OMITS code/msg/meta (live image-search shape)."""
    return {
        "data": {
            "results": [
                {"title": "X", "url": "https://example.com/x.jpg"},
            ]
        }
    }


# -- Model validation tests ----------------------------------------------------

class TestImageSearchModels:
    def test_html_snippet_defaults(self):
        opt = HtmlSnippetOptions()
        assert opt.enable is False
        assert opt.max_tokens == 5000

    def test_html_snippet_max_tokens_bounds(self):
        # API: "Param html_snippet_max_tokens must be at least 100", max 100000
        with pytest.raises(ValidationError):
            HtmlSnippetOptions(max_tokens=99)
        with pytest.raises(ValidationError):
            HtmlSnippetOptions(max_tokens=100001)
        assert HtmlSnippetOptions(max_tokens=100).max_tokens == 100
        assert HtmlSnippetOptions(max_tokens=100000).max_tokens == 100000

    def test_input_model(self):
        inp = ImageSearchInput(type="image", url="https://x.com/a.jpg")
        assert inp.type == "image"
        assert inp.url == "https://x.com/a.jpg"
        assert inp.data is None

    def test_request_basic(self):
        req = ImageSearchRequest(inputs=[{"type": "text", "data": "cats"}])
        assert req.count == 5  # default
        assert req.topic == "general"  # default
        assert req.safesearch == "strict"  # default
        assert req.inputs[0].data == "cats"

    def test_request_requires_inputs(self):
        with pytest.raises(ValidationError):
            ImageSearchRequest(inputs=[])

    def test_count_range(self):
        with pytest.raises(ValidationError):
            ImageSearchRequest(inputs=[{"type": "text", "data": "q"}], count=0)
        with pytest.raises(ValidationError):
            ImageSearchRequest(inputs=[{"type": "text", "data": "q"}], count=11)
        assert ImageSearchRequest(
            inputs=[{"type": "text", "data": "q"}], count=10
        ).count == 10

    def test_invalid_topic_rejected(self):
        with pytest.raises(ValidationError):
            ImageSearchRequest(inputs=[{"type": "text", "data": "q"}], topic="news")

    def test_design_topic_accepted(self):
        req = ImageSearchRequest(
            inputs=[{"type": "text", "data": "q"}], topic="design"
        )
        assert req.topic == "design"

    def test_more_than_one_input_rejected(self):
        # API: 400 "Invalid params. Inputs exceeds 1 entries"
        with pytest.raises(ValidationError):
            ImageSearchRequest(
                inputs=[
                    {"type": "text", "data": "q"},
                    {"type": "image", "url": "https://example.com/a.jpg"},
                ]
            )
        with pytest.raises(ValidationError):
            ImageSearchRequest(inputs=[])

    def test_invalid_safesearch_rejected(self):
        with pytest.raises(ValidationError):
            ImageSearchRequest(
                inputs=[{"type": "text", "data": "q"}], safesearch="medium"
            )


# -- Response parsing tests ----------------------------------------------------

class TestImageSearchResponse:
    def test_parse_basic(self, sample_image_response):
        resp = ImageSearchResponse(**sample_image_response)
        assert resp.code == 0
        assert resp.msg == "success"
        assert len(resp.results) == 1
        assert resp.results[0]["title"] == "Golden Retriever"
        assert resp.results[0]["thumbnail"] == "https://example.com/dog_thumb.jpg"
        assert resp.usage == {"num_search_queries": 1}
        assert resp.latency == 320
        assert resp.warning == ""

    def test_parse_tolerant_no_code_msg_meta(self, tolerant_image_response):
        """Live success envelope may omit code/msg/meta — must not crash."""
        resp = ImageSearchResponse(**tolerant_image_response)
        assert resp.code is None
        assert resp.msg is None
        assert resp.meta is None
        assert len(resp.results) == 1
        assert resp.usage is None
        assert resp.latency is None
        assert resp.warning is None

    def test_results_missing(self):
        resp = ImageSearchResponse(data={})
        assert resp.results == []


# -- Sync resource integration tests ------------------------------------------

class TestImageSearchResource:
    def test_search_builds_text_input(self, mock_http_client, sample_image_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json, "endpoint": endpoint, "method": method}) or sample_image_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            response = client.image_search.search(query="golden retriever")

        assert isinstance(response, ImageSearchResponse)
        payload = captured["json"]
        assert captured["endpoint"] == "/image-search"
        assert captured["method"] == "POST"
        assert payload["inputs"] == [{"type": "text", "data": "golden retriever"}]

    def test_query_and_image_url_together_rejected(self, mock_http_client):
        """The endpoint takes one input, so the two are alternatives.

        This used to build a two-element array that the API answered with
        400 "Inputs exceeds 1 entries" — the request never had a chance.
        """
        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            with pytest.raises(OctenValidationError, match="not both"):
                client.image_search.search(
                    query="similar", image_url="https://example.com/ref.jpg"
                )

        mock_http_client.request.assert_not_called()

    def test_search_builds_single_image_input(self, mock_http_client, sample_image_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_image_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            client.image_search.search(
                image_url="https://example.com/ref.jpg", topic="design", count=3
            )

        payload = captured["json"]
        assert payload["inputs"] == [
            {"type": "image", "url": "https://example.com/ref.jpg"}
        ]
        assert payload["topic"] == "design"
        assert payload["count"] == 3

    def test_inputs_override_used_verbatim(self, mock_http_client, sample_image_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_image_response
        )
        override = [{"type": "image", "url": "https://example.com/only.jpg"}]

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            # query provided but inputs override wins
            client.image_search.search(query="ignored", inputs=override)

        assert captured["json"]["inputs"] == override

    def test_no_input_raises(self, mock_http_client):
        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            with pytest.raises(OctenValidationError):
                client.image_search.search()

    def test_html_snippet_serialized(self, mock_http_client, sample_image_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_image_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            client.image_search.search(
                query="q",
                html_snippet=HtmlSnippetOptions(enable=True, max_tokens=1000),
            )

        assert captured["json"]["html_snippet"] == {"enable": True, "max_tokens": 1000}

    def test_none_params_excluded(self, mock_http_client, sample_image_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_image_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            client.image_search.search(query="q")

        payload = captured["json"]
        assert "time_range" not in payload
        assert "include_domains" not in payload
        assert "html_snippet" not in payload

    def test_timeout_plumbed(self, mock_http_client, sample_image_response):
        mock_http_client.request.return_value = sample_image_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.image_search._client = mock_http_client

            client.image_search.search(query="q", timeout=12.5)

        assert mock_http_client.request.call_args.kwargs["timeout"] == 12.5


# -- Async resource integration tests -----------------------------------------

class TestAsyncImageSearchResource:
    @pytest.mark.asyncio
    async def test_async_search_returns_response(self, mock_async_http_client, sample_image_response):
        mock_async_http_client.request.return_value = sample_image_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.image_search._client = mock_async_http_client

            response = await client.image_search.search(query="cats", count=2)

        assert isinstance(response, ImageSearchResponse)
        mock_async_http_client.request.assert_awaited_once()
        call_kwargs = mock_async_http_client.request.call_args.kwargs
        assert call_kwargs["method"] == "POST"
        assert call_kwargs["endpoint"] == "/image-search"
        assert call_kwargs["json"]["inputs"] == [{"type": "text", "data": "cats"}]
        assert call_kwargs["json"]["count"] == 2
