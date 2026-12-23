"""Unit tests for the Broad Search resource and models"""

import json
import threading
from typing import Any, List, Optional

import pytest
from unittest.mock import MagicMock, AsyncMock
from pydantic import PrivateAttr, ValidationError

import octen
from octen import (
    Octen,
    AsyncOcten,
    SearchOptions,
    SearchRequest,
    BroadSearchRequest,
    BroadSearchResponse,
    HighlightOptions,
)
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient
from octen.core.async_http_client import AsyncHTTPClient


# -- Fixtures ------------------------------------------------------------------

@pytest.fixture
def mock_http_client():
    return MagicMock(spec=HTTPClient)


@pytest.fixture
def mock_async_http_client():
    m = MagicMock(spec=AsyncHTTPClient)
    m.request = AsyncMock()
    return m


@pytest.fixture
def sample_broad_response():
    """A valid /broad-search response mirroring the LIVE shape (note: success
    envelope omits `msg`)."""
    return {
        "code": 0,
        "request_id": "req-broad-1",
        "data": {
            "query": "cloud gpu pricing",
            "queries": ["aws gpu pricing", "gcp gpu pricing"],
            "search_results": [
                {
                    "query": "aws gpu pricing",
                    "results": [
                        {"title": "AWS GPU", "url": "https://aws.example", "highlight": "aws"}
                    ],
                    "latency": 110,
                },
                {
                    "query": "gcp gpu pricing",
                    "results": [
                        {"title": "GCP GPU", "url": "https://gcp.example", "highlight": "gcp"}
                    ],
                    "latency": 120,
                },
            ],
        },
        "meta": {
            "usage": {"num_search_queries": 2, "full_content_tokens": 0},
            "latency": 1649,
            "warning": None,
        },
    }


# -- Model validation tests ----------------------------------------------------

DUMPS = [
    pytest.param(lambda m: m.model_dump(mode="json", exclude_none=True), id="model_dump"),
    pytest.param(lambda m: json.loads(m.model_dump_json(exclude_none=True)), id="model_dump_json"),
]


class TestBroadSearchRequest:
    def test_basic_request(self):
        req = BroadSearchRequest(query="hello")
        assert req.query == "hello"
        assert req.max_queries is None  # unset: the API default applies
        assert req.search_options is None
        assert req.to_dict() == {"query": "hello"}

    def test_max_queries_5_is_sent(self):
        assert BroadSearchRequest(query="q", max_queries=5).to_dict() == {
            "query": "q",
            "max_queries": 5,
        }

    # Release notes 2026-12-23: /broad-search returns up to 10 results per sub-query by default.
    @pytest.mark.parametrize("dump", DUMPS)
    @pytest.mark.parametrize(
        "make_options",
        [lambda: {"language": ["en"]}, lambda: SearchOptions(language=["en"]), dict, SearchOptions],
        ids=["dict", "instance", "empty-dict", "empty-instance"],
    )
    def test_unset_count_is_not_sent(self, make_options, dump):
        options = make_options()
        expected = SearchOptions.model_validate(options).model_dump(mode="json", exclude_none=True)
        del expected["count"]
        assert dump(BroadSearchRequest(query="q", search_options=options)) == {
            "query": "q",
            "search_options": expected,
        }

    @pytest.mark.parametrize("dump", DUMPS)
    @pytest.mark.parametrize("make_options", [dict, SearchOptions], ids=["dict", "instance"])
    @pytest.mark.parametrize("count", [5, 10])
    def test_explicit_count_is_sent(self, count, make_options, dump):
        req = BroadSearchRequest(query="q", search_options=make_options(count=count))
        assert dump(req)["search_options"]["count"] == count

    @pytest.mark.parametrize("dump", DUMPS)
    def test_no_search_options_sends_only_the_query(self, dump):
        assert dump(BroadSearchRequest(query="q")) == {"query": "q"}

    @pytest.mark.parametrize("dump", DUMPS)
    def test_dump_leaves_the_callers_options_unchanged(self, dump):
        options = SearchOptions(language=["en"])
        dump(BroadSearchRequest(query="q", search_options=options))
        assert options.model_fields_set == {"language"}
        assert options.model_dump()["count"] == 5

    # model_copy(update=...) skips validation, leaving a plain dict; 0.16.5 sent it as is.
    @pytest.mark.filterwarnings("ignore:Pydantic serializer warnings")
    @pytest.mark.parametrize("dump", DUMPS)
    @pytest.mark.parametrize(
        "options", [{"language": ["en"]}, {"count": 5}], ids=["no-count", "count"]
    )
    def test_unvalidated_dict_options_are_sent_as_is(self, options, dump):
        req = BroadSearchRequest(query="q").model_copy(update={"search_options": options})
        assert dump(req) == {"query": "q", "search_options": options}

    # API reference 2026-12-23: count defaults to 10 on /broad-search and 5 on /search.
    @pytest.mark.parametrize(
        "make_options",
        [lambda: {"language": ["en"]}, lambda: SearchOptions(language=["en"]), dict, SearchOptions],
        ids=["dict", "instance", "empty-dict", "empty-instance"],
    )
    def test_unset_count_reads_the_broad_search_default(self, make_options):
        req = BroadSearchRequest(query="q", search_options=make_options())
        assert req.search_options.count == 10
        assert isinstance(req.search_options, SearchOptions)
        req.search_options = make_options()
        assert req.search_options.count == 10

    def test_json_schema_declares_the_documented_count_defaults(self):
        defs = BroadSearchRequest.model_json_schema()["$defs"]
        counts = [d["properties"]["count"]["default"] for d in defs.values() if "count" in d["properties"]]
        assert counts == [10]
        assert SearchRequest.model_json_schema()["properties"]["count"]["default"] == 5

    def test_search_options_instance_keeps_only_what_the_caller_set(self):
        highlight = HighlightOptions(enable=True, max_tokens=300)
        options = SearchOptions(language=["en"], highlight=highlight)
        req = BroadSearchRequest(query="q", search_options=options)
        assert req.search_options.model_fields_set == {"language", "highlight"}
        assert req.search_options.highlight == highlight
        assert (options.count, options.model_fields_set) == (5, {"language", "highlight"})

    @pytest.mark.parametrize("options_type", [SearchOptions, octen.BroadSearchOptions])
    def test_request_holds_its_own_copy_of_search_options(self, options_type):
        options = options_type(language=["en"])
        req = BroadSearchRequest(query="q", search_options=options)
        options.count = 8
        assert "count" not in req.to_dict()["search_options"]
        req.search_options.count = 8
        assert req.to_dict()["search_options"]["count"] == 8

    # Expected body is the output of 0.16.6.
    @pytest.mark.parametrize("options_type", [SearchOptions, octen.BroadSearchOptions])
    def test_subclass_defaults_are_kept(self, options_type):
        class Preset(options_type):
            safesearch: Optional[str] = "off"
            include_domains: Optional[List[str]] = ["example.com"]

        req = BroadSearchRequest(query="q", search_options=Preset(language=["en"]))
        assert req.to_dict()["search_options"] == {
            "include_domains": ["example.com"],
            "language": ["en"],
            "time_basis": "auto",
            "format": "text",
            "safesearch": "off",
            "include_images": False,
        }
        assert req.search_options.count == 10
        assert req.search_options.model_fields_set == {"language"}

    @pytest.mark.parametrize("options_type", [SearchOptions, octen.BroadSearchOptions])
    def test_deleted_option_counts_as_unset(self, options_type):
        options = options_type(language=["en"], count=3)
        del options.count
        req = BroadSearchRequest(query="q", search_options=options)
        assert req.search_options.count == 10
        assert "count" not in req.to_dict()["search_options"]

    # Expected body is the output of 0.16.6.
    @pytest.mark.parametrize("options_type", [SearchOptions, octen.BroadSearchOptions])
    def test_deleted_option_is_not_sent(self, options_type):
        options = options_type(language=["en"])
        del options.safesearch
        del options.include_images
        req = BroadSearchRequest(query="q", search_options=options)
        assert req.to_dict()["search_options"] == {
            "language": ["en"],
            "time_basis": "auto",
            "format": "text",
        }

    @pytest.mark.parametrize("options_type", [SearchOptions, octen.BroadSearchOptions])
    def test_subclass_with_uncopyable_state_is_accepted(self, options_type):
        class Locked(options_type):
            _lock: Any = PrivateAttr(default_factory=threading.Lock)

        req = BroadSearchRequest(query="q", search_options=Locked(count=3))
        assert req.to_dict()["search_options"]["count"] == 3

    def test_broad_search_options_is_exported(self):
        for package in (octen, octen.models):
            assert "BroadSearchOptions" in package.__all__
            assert package.BroadSearchOptions is type(
                BroadSearchRequest(query="q", search_options={}).search_options
            )

    def test_search_request_instance_is_still_accepted_as_options(self):
        req = BroadSearchRequest(query="q", search_options=SearchRequest(query="other", count=3))
        assert req.to_dict()["search_options"]["count"] == 3
        assert "query" not in req.to_dict()["search_options"]
        assert req.search_options.model_fields_set == {"count"}

    # exclude_defaults drops a value equal to the default, which is now 10; the rest is unchanged since 084e5bc.
    @pytest.mark.parametrize(
        "options, kwargs, expected",
        [
            (None, {"exclude_defaults": True}, {"query": "q"}),
            (None, {"exclude_unset": True}, {"query": "q"}),
            (
                {"language": ["en"]},
                {"exclude_defaults": True},
                {"query": "q", "search_options": {"language": ["en"]}},
            ),
            (
                {"language": ["en"]},
                {"exclude_unset": True},
                {"query": "q", "search_options": {"language": ["en"]}},
            ),
            (
                {"count": 5},
                {"exclude_defaults": True},
                {"query": "q", "search_options": {"count": 5}},
            ),
            ({"count": 10}, {"exclude_defaults": True}, {"query": "q", "search_options": {}}),
            ({"count": 5}, {"exclude_unset": True}, {"query": "q", "search_options": {"count": 5}}),
            ({"language": ["en"]}, {"include": {"query"}}, {"query": "q"}),
            (
                {"language": ["en"]},
                {"include": {"search_options": {"language"}}},
                {"search_options": {"language": ["en"]}},
            ),
            (
                {"language": ["en"]},
                {"exclude": {"search_options"}},
                {"query": "q", "max_queries": None},
            ),
        ],
    )
    def test_dump_arguments_still_apply(self, options, kwargs, expected):
        fields = {} if options is None else {"search_options": options}
        req = BroadSearchRequest(query="q", **fields)
        assert req.model_dump(mode="json", **kwargs) == expected
        assert json.loads(req.model_dump_json(**kwargs)) == expected

    @pytest.mark.parametrize("dump", DUMPS)
    def test_search_request_still_sends_its_default_count(self, dump):
        assert dump(SearchRequest(query="q"))["count"] == 5

    def test_full_request(self):
        req = BroadSearchRequest(
            query="hello",
            max_queries=10,
            search_options=SearchOptions(count=20, format="markdown"),
        )
        assert req.max_queries == 10
        assert req.search_options.count == 20
        assert req.search_options.format == "markdown"

    def test_query_length_limit(self):
        assert len(BroadSearchRequest(query="x" * 1000).query) == 1000
        with pytest.raises(ValidationError):
            BroadSearchRequest(query="x" * 1001)

    def test_max_queries_out_of_range_rejected(self):
        with pytest.raises(ValidationError):
            BroadSearchRequest(query="hi", max_queries=0)
        with pytest.raises(ValidationError):
            BroadSearchRequest(query="hi", max_queries=31)

    def test_max_queries_boundaries_accepted(self):
        assert BroadSearchRequest(query="hi", max_queries=1).max_queries == 1
        assert BroadSearchRequest(query="hi", max_queries=30).max_queries == 30

    def test_search_options_validates_inner_fields(self):
        with pytest.raises(ValidationError):
            SearchOptions(count=101)
        with pytest.raises(ValidationError):
            SearchOptions(format="bogus")
        # Not in the public API reference: refused like any unknown field.
        with pytest.raises(ValidationError):
            SearchOptions(topic="news")

    @pytest.mark.parametrize("value", ["standard", "dynamic"])
    def test_result_type_rides_in_search_options(self, value):
        req = BroadSearchRequest(query="q", search_options=SearchOptions(result_type=value))
        dumped = req.model_dump(exclude_none=True, mode="json")
        assert dumped["search_options"]["result_type"] == value
        assert "result_type" not in {k: v for k, v in dumped.items() if k != "search_options"}

    @pytest.mark.parametrize("value", ["fast", "Dynamic", "", " "])
    def test_result_type_rejects_other_values(self, value):
        with pytest.raises(ValidationError):
            SearchOptions(result_type=value)


class TestBroadSearchResponse:
    def test_parse(self, sample_broad_response):
        resp = BroadSearchResponse(**sample_broad_response)
        assert resp.code == 0
        assert resp.query == "cloud gpu pricing"
        assert resp.queries == ["aws gpu pricing", "gcp gpu pricing"]
        assert len(resp.search_results) == 2
        assert resp.search_results[0]["query"] == "aws gpu pricing"
        assert resp.search_results[0]["results"][0]["title"] == "AWS GPU"
        assert resp.usage["num_search_queries"] == 2
        assert resp.latency == 1649

    def test_missing_fields_dont_crash(self):
        # Tolerant envelope (parity with Image/Video search): code/msg/meta may
        # all be omitted by the live success payload — only `data` is required.
        resp = BroadSearchResponse(data={})
        assert resp.code is None
        assert resp.msg is None
        assert resp.queries == []
        assert resp.search_results == []
        assert resp.query is None
        assert resp.usage is None and resp.latency is None and resp.warning is None


# -- Resource tests ------------------------------------------------------------

class TestBroadSearchResource:
    def test_returns_response_and_uses_endpoint(self, mock_http_client, sample_broad_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"method": method, "endpoint": endpoint, "json": json, **kw})
            or sample_broad_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            response = client.search.broad_search(
                query="cloud gpu pricing", max_queries=3, count=10
            )

        assert isinstance(response, BroadSearchResponse)
        assert len(response.search_results) == 2
        assert captured["method"] == "POST"
        assert captured["endpoint"] == "/broad-search"

    def test_payload_nests_search_options(self, mock_http_client, sample_broad_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_broad_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.broad_search(
                query="q",
                max_queries=4,
                count=10,
                highlight=HighlightOptions(enable=True, max_tokens=300),
            )

        payload = captured["json"]
        assert payload["query"] == "q"
        assert payload["max_queries"] == 4
        assert payload["search_options"]["count"] == 10
        assert "topic" not in payload["search_options"]
        assert payload["search_options"]["highlight"] == {"enable": True, "max_tokens": 300}
        # query/max_queries stay at the top level, not inside search_options
        assert "query" not in payload["search_options"]
        assert "max_queries" not in payload["search_options"]

    def test_language_nested_in_search_options(self, mock_http_client, sample_broad_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_broad_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.broad_search(query="ai news", max_queries=2, language=["en"], count=2)

        payload = captured["json"]
        # language rides INSIDE search_options for broad_search, never top-level
        assert payload["search_options"]["language"] == ["en"]
        assert "language" not in payload

    def test_language_omitted_when_unset(self, mock_http_client, sample_broad_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_broad_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.broad_search(query="ai news", max_queries=2, count=2)

        payload = captured["json"]
        assert "language" not in payload["search_options"]

    def test_unset_options_omitted_when_unset(self, mock_http_client, sample_broad_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_broad_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.broad_search(query="q", max_queries=2, count=3)

        payload = captured["json"]
        # Only the options that were set are nested; unset ones are omitted.
        assert payload["search_options"] == {"count": 3}

    def test_payload_omits_search_options_when_no_options(self, mock_http_client, sample_broad_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_broad_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client

            client.search.broad_search(query="q", max_queries=2)

        payload = captured["json"]
        assert payload == {"query": "q", "max_queries": 2}

    def test_invalid_max_queries_rejected_at_resource(self, mock_http_client):
        """Out-of-range values fail at the public boundary as OctenValidationError.

        The published range is 1-30. The server turns an explicit
        ``max_queries=0`` into its default, which the client must not
        imitate: 0 is not a value the caller can ask for, so it fails here
        rather than silently becoming the default.
        """
        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client
            for value in (0, 31, 99, -1):
                with pytest.raises(OctenValidationError):
                    client.search.broad_search(query="q", max_queries=value)
            mock_http_client.request.assert_not_called()

    def test_max_queries_boundaries_are_forwarded(self, mock_http_client, sample_broad_response):
        mock_http_client.request.return_value = sample_broad_response
        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.search._client = mock_http_client
            for value in (1, 30):
                client.search.broad_search(query="q", max_queries=value)
                assert mock_http_client.request.call_args.kwargs["json"]["max_queries"] == value


class TestAsyncBroadSearchResource:
    @pytest.mark.asyncio
    async def test_async_broad_search(self, mock_async_http_client, sample_broad_response):
        mock_async_http_client.request.return_value = sample_broad_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.search._client = mock_async_http_client

            response = await client.search.broad_search(
                query="q", max_queries=3, count=5
            )

        assert isinstance(response, BroadSearchResponse)
        assert len(response.search_results) == 2
        call_kwargs = mock_async_http_client.request.call_args.kwargs
        assert call_kwargs["method"] == "POST"
        assert call_kwargs["endpoint"] == "/broad-search"
        assert call_kwargs["json"]["search_options"]["count"] == 5
