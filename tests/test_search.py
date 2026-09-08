"""Test Search API"""

import pytest
from unittest.mock import MagicMock
from pydantic import ValidationError
from octen import Octen
from octen.core.http_client import HTTPClient
from octen.models.search import (
    SearchRequest,
    SearchResponse,
    HighlightOptions,
    FullContentOptions,
)


def test_search_request_basic():
    """Test basic search request"""
    request = SearchRequest(query="test query")
    assert request.query == "test query"
    assert request.count == 5  # default value
    assert request.topic == "general"  # default value


def test_search_request_full():
    """Test complete search request"""
    request = SearchRequest(
        query="Python",
        topic="news",
        count=10,
        include_domains=["github.com"],
        exclude_domains=["pinterest.com"],
        time_range="week",
        include_images=True,
        highlight=HighlightOptions(enable=True, max_tokens=300),
        full_content=FullContentOptions(enable=True, max_tokens=1000),
    )
    assert request.query == "Python"
    assert request.topic == "news"
    assert request.count == 10
    assert request.include_domains == ["github.com"]
    assert request.time_range == "week"
    assert request.include_images is True


def test_include_videos_not_a_search_param():
    """The API reference documents include_videos on /extract only."""
    with pytest.raises(ValidationError):
        SearchRequest(query="Python", include_videos=True)


def test_search_request_language():
    """Test the language filter param (list of ISO 639-1 codes)."""
    request = SearchRequest(query="test", language=["en", "ja"])
    assert request.language == ["en", "ja"]

    # Defaults to None (omitted) when unset
    assert SearchRequest(query="test").language is None

    # No client-side enum validation: the server validates authoritatively,
    # so an unknown-looking code still constructs fine (server would 400).
    assert SearchRequest(query="test", language=["xx"]).language == ["xx"]


def test_search_request_validation():
    """Test request validation"""
    # Query string too long
    with pytest.raises(ValidationError):
        SearchRequest(query="x" * 501)

    # Result count out of range
    with pytest.raises(ValidationError):
        SearchRequest(query="test", count=0)

    with pytest.raises(ValidationError):
        SearchRequest(query="test", count=101)

    # Invalid topic
    with pytest.raises(ValidationError):
        SearchRequest(query="test", topic="invalid")

    # Invalid time_range
    with pytest.raises(ValidationError):
        SearchRequest(query="test", time_range="decade")


def test_search_request_filter_constraints():
    """Test domain/text filter limits, per docs.octen.ai/api-reference/search"""
    # Domains: up to 1200 entries, each up to 60 characters. A hostname is
    # routinely longer than a text-filter substring, so the two limits differ.
    SearchRequest(query="test", include_domains=["x" * 56 + ".com"])  # 60 chars
    SearchRequest(query="test", exclude_domains=[f"d{i}.com" for i in range(1200)])
    with pytest.raises(ValidationError):
        SearchRequest(query="test", include_domains=["x" * 61])
    with pytest.raises(ValidationError):
        SearchRequest(query="test", exclude_domains=[f"d{i}.com" for i in range(1201)])

    # Text filters: at most 5 entries, each at most 30 characters
    with pytest.raises(ValidationError):
        SearchRequest(query="test", include_text=["x" * 31])
    with pytest.raises(ValidationError):
        SearchRequest(query="test", include_text=["a", "b", "c", "d", "e", "f"])


def test_highlight_options():
    """Test highlight options"""
    options = HighlightOptions(enable=True, max_tokens=500)
    assert options.enable is True
    assert options.max_tokens == 500

    options_default = HighlightOptions()
    assert options_default.enable is True
    assert options_default.max_tokens == 512

    # max_tokens upper bound is 20000
    with pytest.raises(ValidationError):
        HighlightOptions(max_tokens=20001)


def test_full_content_options():
    """Test full content options"""
    options = FullContentOptions(enable=True, max_tokens=2000)
    assert options.enable is True
    assert options.max_tokens == 2000

    options_default = FullContentOptions()
    assert options_default.enable is False
    assert options_default.max_tokens == 2048

    # max_tokens lower bound is 100
    with pytest.raises(ValidationError):
        FullContentOptions(max_tokens=99)


class TestSearchResourcePayload:
    """Verify the JSON body the search resource actually sends."""

    @pytest.fixture
    def mock_http_client(self):
        return MagicMock(spec=HTTPClient)

    @pytest.fixture
    def sample_search_response(self):
        return {
            "code": 0,
            "msg": "success",
            "data": {"query": "pizza", "results": []},
            "meta": {"usage": {"num_search_queries": 1}, "latency": 100},
        }

    def _capture(self, mock_http_client, sample_search_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"method": method, "endpoint": endpoint, "json": json})
            or sample_search_response
        )
        return captured

    def test_params_passed_through_in_body(self, mock_http_client, sample_search_response):
        captured = self._capture(mock_http_client, sample_search_response)

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.search(query="best local pizza", topic="news", count=2)

        assert captured["endpoint"] == "/search"
        assert captured["json"]["topic"] == "news"
        assert captured["json"]["count"] == 2

    def test_unset_params_omitted_when_unset(self, mock_http_client, sample_search_response):
        captured = self._capture(mock_http_client, sample_search_response)

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.search(query="best local pizza")

        # Unset optional params are omitted, not sent as defaults
        assert captured["json"] == {"query": "best local pizza"}

    def test_language_lands_top_level_in_body(self, mock_http_client, sample_search_response):
        captured = self._capture(mock_http_client, sample_search_response)

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.search(query="climate change", language=["ja"], count=3)

        # language is a TOP-LEVEL field on /search (not nested)
        assert captured["json"]["language"] == ["ja"]

    def test_language_omitted_when_unset(self, mock_http_client, sample_search_response):
        captured = self._capture(mock_http_client, sample_search_response)

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.search(query="climate change", count=3)

        # When language isn't passed, no `language` key is sent (not `[]`)
        assert "language" not in captured["json"]


def test_search_response():
    """Test search response"""
    response_data = {
        "code": 0,
        "msg": "success",
        "data": {
            "query": "test",
            "results": [
                {
                    "title": "Test Result",
                    "url": "https://example.com",
                    "highlight": "Test highlight",
                    "favicon": "https://example.com/favicon.ico",
                    "images": ["https://example.com/a.png"],
                }
            ],
        },
        "meta": {
            "usage": {"num_search_queries": 1, "full_content_tokens": 100},
            "latency": 500,
        },
    }

    response = SearchResponse(**response_data)
    assert response.code == 0
    assert response.msg == "success"
    assert len(response.results) == 1
    assert response.results[0]["title"] == "Test Result"
    assert response.results[0]["favicon"] == "https://example.com/favicon.ico"
    assert response.query == "test"
    assert response.usage["num_search_queries"] == 1
    assert response.latency == 500


class TestAsyncUnknownKwargs:
    """A misspelled parameter must fail loudly, naming the parameter.

    The async search methods used to cherry-pick keys out of ``**kwargs``, so
    an unknown one was dropped in silence and a misspelled filter came back as
    a successful, unfiltered search. A guard raised OctenValidationError for
    it; now the signatures are explicit, so Python itself raises TypeError and
    names the keyword — the same thing the sync methods have always done.
    """

    @pytest.mark.asyncio
    async def test_typo_rejected(self):
        from octen import AsyncOcten

        async with AsyncOcten(api_key="octen-test-key") as client:
            with pytest.raises(TypeError, match="include_domain"):
                await client.search.search(query="cat", include_domain=["github.com"])

    @pytest.mark.asyncio
    async def test_include_videos_rejected(self):
        from octen import AsyncOcten

        async with AsyncOcten(api_key="octen-test-key") as client:
            with pytest.raises(TypeError, match="include_videos"):
                await client.search.search(query="cat", include_videos=True)

    @pytest.mark.asyncio
    async def test_broad_search_typo_rejected(self):
        from octen import AsyncOcten

        async with AsyncOcten(api_key="octen-test-key") as client:
            with pytest.raises(TypeError, match="max_quries"):
                await client.search.broad_search(query="cat", max_quries=2)

    @pytest.mark.asyncio
    async def test_sync_and_async_agree_on_the_exception(self):
        from octen import AsyncOcten, Octen

        with Octen(api_key="octen-test-key") as sync_client:
            with pytest.raises(TypeError) as sync_info:
                sync_client.search.search(query="cat", include_domain=["github.com"])

        async with AsyncOcten(api_key="octen-test-key") as async_client:
            with pytest.raises(TypeError) as async_info:
                await async_client.search.search(query="cat", include_domain=["github.com"])

        assert type(sync_info.value) is type(async_info.value)


class TestWireIntent:
    """What reaches the wire must match what the caller asked for."""

    @staticmethod
    def _pair():
        from unittest.mock import MagicMock
        from octen import Octen
        from octen.core.http_client import HTTPClient

        http = MagicMock(spec=HTTPClient)
        http.request.return_value = {
            "code": 0, "msg": "success", "data": {"results": []}, "meta": {},
        }
        client = Octen(api_key="octen-test-key")
        client._http_client = http
        client.search._client = http
        return client, http

    def test_unset_fields_are_omitted_entirely(self):
        client, http = self._pair()
        client.search.search(query="q")
        payload = http.request.call_args.kwargs["json"]
        assert payload == {"query": "q"}
        assert all(value is not None for value in payload.values())

    def test_explicit_false_is_preserved(self):
        client, http = self._pair()
        client.search.search(query="q", include_images=False)
        assert http.request.call_args.kwargs["json"]["include_images"] is False

    def test_no_json_null_ever_reaches_the_wire(self):
        client, http = self._pair()
        client.search.search(query="q", topic="news", count=1, include_images=False)
        payload = http.request.call_args.kwargs["json"]
        assert None not in payload.values()

    def test_iso_date_strings_are_sent_verbatim(self):
        client, http = self._pair()
        client.search.search(
            query="q", start_time="2026-01-01", end_time="2026-01-31T23:59:59Z"
        )
        payload = http.request.call_args.kwargs["json"]
        assert payload["start_time"] == "2026-01-01"
        assert payload["end_time"] == "2026-01-31T23:59:59Z"

    def test_nested_option_objects_serialize_as_json_types(self):
        from octen.models.search import HighlightOptions

        client, http = self._pair()
        client.search.search(query="q", highlight=HighlightOptions(enable=True, max_tokens=300))
        payload = http.request.call_args.kwargs["json"]
        assert payload["highlight"] == {"enable": True, "max_tokens": 300}
