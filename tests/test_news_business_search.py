"""Test News Search and Business Search.

Both are their own endpoints rather than ``search`` with a flag, and both take
a narrower parameter set than ``/search``. These pin the two things that went
wrong elsewhere: the endpoint actually called, and a client-side default
sneaking into the body for a block the server already defaults.
"""

import pytest
from unittest.mock import MagicMock
from pydantic import ValidationError
from octen import Octen
from octen.core.http_client import HTTPClient
from octen.models.search import (
    CommonSearchOptions,
    SearchOptions,
    NewsSearchRequest,
    NewsSearchResponse,
    BusinessSearchRequest,
    BusinessSearchResponse,
    SubjectsOptions,
    EntitiesOptions,
    BusinessRecordOptions,
)


# ---- models -----------------------------------------------------------------

SEARCH_ONLY = {"result_type", "include_text", "exclude_text", "format", "safesearch",
               "include_images"}


def test_new_requests_do_not_inherit_search_only_params():
    """``/news-search`` and ``/business-search`` take none of these.

    They extend CommonSearchOptions for exactly this reason — inheriting from
    SearchOptions would advertise six parameters the endpoints ignore, and
    would quietly pick up the seventh the day `search` grows one.
    """
    for model in (NewsSearchRequest, BusinessSearchRequest):
        leaked = SEARCH_ONLY & set(model.model_fields)
        assert leaked == set(), f"{model.__name__} inherited {leaked}"


def test_search_still_has_its_own_params():
    """The split must not have cost `search` anything."""
    assert SEARCH_ONLY <= set(SearchOptions.model_fields)
    assert SEARCH_ONLY & set(CommonSearchOptions.model_fields) == set()


def test_common_options_are_shared_not_restated():
    shared = {"count", "include_domains", "exclude_domains", "language",
              "time_basis", "time_range", "start_time", "end_time",
              "highlight", "full_content"}
    assert shared <= set(CommonSearchOptions.model_fields)
    for model in (NewsSearchRequest, BusinessSearchRequest, SearchOptions):
        assert shared <= set(model.model_fields), model.__name__


@pytest.mark.parametrize("opts,bad", [
    (SubjectsOptions, {"count": 6}),          # 1-5
    (SubjectsOptions, {"max_sub_news": 21}),  # 1-20
    (EntitiesOptions, {"count": 21}),         # 1-20
    (EntitiesOptions, {"max_activities": 0}),
    (EntitiesOptions, {"max_news": 21}),
    (BusinessRecordOptions, {"count": 0}),     # 1-20
    (BusinessRecordOptions, {"count": 21}),
    (BusinessRecordOptions, {"sources": ["sec"]}),  # enum: edgar
])
def test_option_bounds_match_the_reference(opts, bad):
    with pytest.raises(ValidationError):
        opts(**bad)


def test_responses_expose_their_own_block():
    news = NewsSearchResponse(
        code=0, msg="ok",
        data={"query": "q", "results": [], "subjects": [{"name": "S"}]},
        meta={},
    )
    assert news.subjects == [{"name": "S"}]
    assert news.results == []

    biz = BusinessSearchResponse(
        code=0, msg="ok",
        data={"query": "q", "results": [], "entities": [{"name": "NVIDIA"}]},
        meta={},
    )
    assert biz.entities == [{"name": "NVIDIA"}]

    record = {"source": "edgar", "title": "10-K", "url": "https://www.sec.gov/x",
              "entities": [{"type": "company", "role": "issuer", "name": "NVIDIA",
                            "identifiers": {"sec_cik": "0001045810", "stock_ticker": "NVDA"}}]}
    biz = BusinessSearchResponse(code=0, msg="ok", data={"results": [], "records": [record]}, meta={})
    assert biz.records == [record]


def test_missing_block_reads_as_empty_not_none():
    """A response without the block is the normal `enable: false` case."""
    news = NewsSearchResponse(code=0, msg="ok", data={"results": []}, meta={})
    assert news.subjects == []
    biz = BusinessSearchResponse(code=0, msg="ok", data={"results": []}, meta={})
    assert biz.entities == []
    assert biz.records == []


# ---- the body actually sent --------------------------------------------------

class TestPayload:
    """Verify the JSON body each resource sends, and to which endpoint."""

    @pytest.fixture
    def mock_http_client(self):
        return MagicMock(spec=HTTPClient)

    @pytest.fixture
    def envelope(self):
        return {
            "code": 0,
            "msg": "success",
            "data": {"query": "q", "results": []},
            "meta": {"usage": {"num_search_queries": 1}, "latency": 100},
        }

    def _capture(self, mock_http_client, envelope):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"method": method, "endpoint": endpoint, "json": json})
            or envelope
        )
        return captured

    def _client(self, mock_http_client):
        client = Octen(api_key="octen-test-key")
        client._http_client = mock_http_client
        client.search._client = mock_http_client
        return client

    def test_news_search_hits_its_own_endpoint(self, mock_http_client, envelope):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.news_search(query="EU AI Act", count=3)

        assert captured["endpoint"] == "/news-search"
        assert captured["json"] == {"query": "EU AI Act", "count": 3}

    def test_news_search_sends_no_topic(self, mock_http_client, envelope):
        """It used to be `search` with topic forced; the parameter is gone."""
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.news_search(query="q")

        assert "topic" not in captured["json"]

    def test_subjects_sent_when_given_and_omitted_when_not(self, mock_http_client, envelope):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.news_search(query="q", subjects=SubjectsOptions(count=3))
        assert captured["json"]["subjects"] == {"count": 3}

        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.news_search(query="q")
        # On by default at the API; sending our own copy would pin that default
        # here the next time the API moves it.
        assert "subjects" not in captured["json"]

    def test_business_search_hits_its_own_endpoint(self, mock_http_client, envelope):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.business_search(
                query="compare Stripe and Adyen",
                entities=EntitiesOptions(count=2),
            )

        assert captured["endpoint"] == "/business-search"
        assert captured["json"]["query"] == "compare Stripe and Adyen"
        assert captured["json"]["entities"] == {"count": 2}

    @pytest.mark.parametrize("records", [
        BusinessRecordOptions(enable=True, count=20, sources=["edgar"]),
        {"enable": True, "count": 20, "sources": ["edgar"]},
    ])
    def test_records_sent_when_given(self, mock_http_client, envelope, records):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.business_search(query="NVIDIA 10-K", records=records)

        assert captured["json"]["records"] == {"enable": True, "count": 20, "sources": ["edgar"]}

    def test_records_can_be_turned_off(self, mock_http_client, envelope):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.business_search(query="q", records={"enable": False})

        assert captured["json"] == {"query": "q", "records": {"enable": False}}

    def test_records_is_keyword_only(self, mock_http_client, envelope):
        """Added after timeout, so positional calls keep binding as before."""
        self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            with pytest.raises(TypeError):
                client.search.business_search("q", *([None] * 12), {"enable": False})

    def test_entities_omitted_when_not_given(self, mock_http_client, envelope):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.business_search(query="Anthropic")

        assert captured["json"] == {"query": "Anthropic"}

    def test_shared_filters_land_top_level(self, mock_http_client, envelope):
        captured = self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            client.search.news_search(
                query="q", language=["de"], time_range="week",
                include_domains=["reuters.com"],
            )

        assert captured["json"]["language"] == ["de"]
        assert captured["json"]["time_range"] == "week"
        assert captured["json"]["include_domains"] == ["reuters.com"]

    def test_search_only_params_are_a_call_error(self, mock_http_client, envelope):
        """A wrong call shape is a TypeError, not a body the API will ignore."""
        self._capture(mock_http_client, envelope)
        with self._client(mock_http_client) as client:
            with pytest.raises(TypeError):
                client.search.news_search(query="q", include_images=True)
            with pytest.raises(TypeError):
                client.search.business_search(query="q", safesearch="off")


# ---- pulse search: flat like the family, sharing almost none of it ----------

def test_pulse_takes_none_of_the_family_filters():
    """A destination predictor has no filters to offer.

    It extends OctenRequestModel rather than CommonSearchOptions for this
    reason — the base's seven filters are all parameters the endpoint ignores.
    """
    from octen.models.search import PulseSearchRequest

    for absent in ("include_domains", "exclude_domains", "include_text", "exclude_text",
                   "language", "time_basis", "time_range", "start_time", "end_time",
                   "format", "topic"):
        assert absent not in PulseSearchRequest.model_fields, absent


def test_pulse_count_caps_an_order_of_magnitude_lower():
    from pydantic import ValidationError
    from octen.models.search import PulseSearchRequest

    PulseSearchRequest(query="q", count=10)
    with pytest.raises(ValidationError):
        PulseSearchRequest(query="q", count=11)


@pytest.mark.parametrize("bad", [{"mode": "turbo"}, {"safesearch": "maybe"}])
def test_pulse_enums_match_the_reference(bad):
    from pydantic import ValidationError
    from octen.models.search import PulseSearchRequest

    with pytest.raises(ValidationError):
        PulseSearchRequest(query="q", **bad)


def test_pulse_response_exposes_billed_mode():
    from octen.models.search import PulseSearchResponse

    r = PulseSearchResponse(
        code=0, msg="ok",
        data={"query": "q", "results": [{"title": "T", "url": "github.com/docs"}]},
        meta={"usage": {"billed_mode": "lite"}},
    )
    assert r.billed_mode == "lite"
    # Returned as the API sent it: no scheme, and the SDK does not invent one.
    assert r.results[0]["url"] == "github.com/docs"


def test_pulse_response_without_usage_has_no_billed_mode():
    from octen.models.search import PulseSearchResponse

    r = PulseSearchResponse(code=0, msg="ok", data={"results": []}, meta={})
    assert r.billed_mode is None


def test_no_search_model_offers_country():
    """`country` was removed in 0.7.4 and the API ignores it.

    Verified 2026-10-29: `/search` returns 200 for `country` and gives
    identical results for no value, `JP`, `DE` and the invalid `ZZ`. It is
    accepted and discarded, so offering it would promise a bias that does not
    happen — and the 0.7.2 changelog entry that added it still reads as
    current out of context, which is how it keeps being reported as supported.
    """
    from octen.models.search import (
        CommonSearchOptions, SearchOptions, SearchRequest, BroadSearchRequest,
        NewsSearchRequest, BusinessSearchRequest, PulseSearchRequest,
    )

    for model in (CommonSearchOptions, SearchOptions, SearchRequest, BroadSearchRequest,
                  NewsSearchRequest, BusinessSearchRequest, PulseSearchRequest):
        assert "country" not in model.model_fields, f"{model.__name__} offers country"
