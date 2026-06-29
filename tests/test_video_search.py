"""Unit tests for the Video Search resource and models (invite-only beta)"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from pydantic import ValidationError

from octen import Octen, AsyncOcten
from octen.core.http_client import HTTPClient
from octen.core.async_http_client import AsyncHTTPClient
from octen.models import (
    VideoSearchInput,
    VideoMatchSegment,
    VideoSearchRequest,
    VideoSearchResponse,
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
def sample_video_response():
    """A valid video-search response payload (with code/msg/meta)."""
    return {
        "code": 0,
        "msg": "success",
        "data": {
            "results": [
                {
                    "title": "How to make pasta",
                    "url": "https://example.com/v1",
                    "source_page": "https://example.com/watch?v=1",
                    "description": "A cooking tutorial",
                    "cover_url": "https://example.com/cover.jpg",
                    "duration_seconds": 305,
                    "match_segment": {"start_seconds": 12.0, "end_seconds": 48.5},
                    "authors": "Chef Octen",
                    "time_published": "2023-01-01T00:00:00Z",
                    "time_last_crawled": "2024-05-01T00:00:00Z",
                }
            ]
        },
        "meta": {
            "usage": {"num_search_queries": 1},
            "latency": 420,
            "warning": "",
        },
    }


@pytest.fixture
def tolerant_video_response():
    """A success envelope that OMITS code/msg/meta (live video-search shape)."""
    return {
        "data": {
            "results": [
                {"title": "X", "url": "https://example.com/v"},
            ]
        }
    }


# -- Model validation tests ----------------------------------------------------

class TestVideoSearchModels:
    def test_input_defaults_text_type(self):
        inp = VideoSearchInput(data="cooking")
        assert inp.type == "text"
        assert inp.data == "cooking"

    def test_input_requires_data(self):
        with pytest.raises(ValidationError):
            VideoSearchInput()

    def test_match_segment(self):
        seg = VideoMatchSegment(start_seconds=1.0, end_seconds=2.0)
        assert seg.start_seconds == 1.0
        assert seg.end_seconds == 2.0

    def test_request_basic(self):
        req = VideoSearchRequest(inputs=[{"type": "text", "data": "pasta"}])
        assert req.count == 5  # default
        assert req.safesearch == "strict"  # default
        assert req.inputs[0].data == "pasta"

    def test_request_requires_inputs(self):
        with pytest.raises(ValidationError):
            VideoSearchRequest(inputs=[])

    def test_count_range(self):
        with pytest.raises(ValidationError):
            VideoSearchRequest(inputs=[{"type": "text", "data": "q"}], count=0)
        with pytest.raises(ValidationError):
            VideoSearchRequest(inputs=[{"type": "text", "data": "q"}], count=11)
        assert VideoSearchRequest(
            inputs=[{"type": "text", "data": "q"}], count=10
        ).count == 10

    def test_invalid_time_range_rejected(self):
        with pytest.raises(ValidationError):
            VideoSearchRequest(
                inputs=[{"type": "text", "data": "q"}], time_range="decade"
            )

    def test_invalid_safesearch_rejected(self):
        with pytest.raises(ValidationError):
            VideoSearchRequest(
                inputs=[{"type": "text", "data": "q"}], safesearch="medium"
            )


# -- Response parsing tests ----------------------------------------------------

class TestVideoSearchResponse:
    def test_parse_basic(self, sample_video_response):
        resp = VideoSearchResponse(**sample_video_response)
        assert resp.code == 0
        assert resp.msg == "success"
        assert len(resp.results) == 1
        r = resp.results[0]
        assert r["title"] == "How to make pasta"
        assert r["duration_seconds"] == 305
        assert r["match_segment"]["start_seconds"] == 12.0
        assert resp.usage == {"num_search_queries": 1}
        assert resp.latency == 420
        assert resp.warning == ""

    def test_parse_tolerant_no_code_msg_meta(self, tolerant_video_response):
        """Live success envelope may omit code/msg/meta — must not crash."""
        resp = VideoSearchResponse(**tolerant_video_response)
        assert resp.code is None
        assert resp.msg is None
        assert resp.meta is None
        assert len(resp.results) == 1
        assert resp.usage is None
        assert resp.latency is None
        assert resp.warning is None

    def test_results_missing(self):
        resp = VideoSearchResponse(data={})
        assert resp.results == []


# -- Sync resource integration tests ------------------------------------------

class TestVideoSearchResource:
    def test_search_builds_text_input(self, mock_http_client, sample_video_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json, "endpoint": endpoint, "method": method}) or sample_video_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.video_search._client = mock_http_client

            response = client.video_search.search(query="how to make pasta")

        assert isinstance(response, VideoSearchResponse)
        payload = captured["json"]
        assert captured["endpoint"] == "/video-search"
        assert captured["method"] == "POST"
        assert payload["inputs"] == [{"type": "text", "data": "how to make pasta"}]

    def test_query_required(self, mock_http_client):
        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.video_search._client = mock_http_client

            with pytest.raises(TypeError):
                client.video_search.search()

    def test_optional_fields_serialized(self, mock_http_client, sample_video_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_video_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.video_search._client = mock_http_client

            client.video_search.search(
                query="q",
                count=7,
                time_range="week",
                safesearch="off",
            )

        payload = captured["json"]
        assert payload["count"] == 7
        assert payload["time_range"] == "week"
        assert payload["safesearch"] == "off"

    def test_none_params_excluded(self, mock_http_client, sample_video_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_video_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.video_search._client = mock_http_client

            client.video_search.search(query="q")

        payload = captured["json"]
        assert "time_range" not in payload
        assert "start_time" not in payload
        assert "end_time" not in payload

    def test_timeout_plumbed(self, mock_http_client, sample_video_response):
        mock_http_client.request.return_value = sample_video_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.video_search._client = mock_http_client

            client.video_search.search(query="q", timeout=15.0)

        assert mock_http_client.request.call_args.kwargs["timeout"] == 15.0


# -- Async resource integration tests -----------------------------------------

class TestAsyncVideoSearchResource:
    @pytest.mark.asyncio
    async def test_async_search_returns_response(self, mock_async_http_client, sample_video_response):
        mock_async_http_client.request.return_value = sample_video_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.video_search._client = mock_async_http_client

            response = await client.video_search.search(query="pasta", count=2)

        assert isinstance(response, VideoSearchResponse)
        mock_async_http_client.request.assert_awaited_once()
        call_kwargs = mock_async_http_client.request.call_args.kwargs
        assert call_kwargs["method"] == "POST"
        assert call_kwargs["endpoint"] == "/video-search"
        assert call_kwargs["json"]["inputs"] == [{"type": "text", "data": "pasta"}]
        assert call_kwargs["json"]["count"] == 2
