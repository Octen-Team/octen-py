"""Unit tests for the Extract resource and models"""

import inspect
import json
from pathlib import Path

import pytest
from unittest.mock import MagicMock, AsyncMock
from pydantic import ValidationError

import octen.models
from octen import Octen, AsyncOcten
from octen.core.exceptions import OctenAPIError
from octen.core.http_client import HTTPClient
from octen.core.async_http_client import AsyncHTTPClient
from octen.async_client import AsyncExtractResource
from octen.models import (
    ExtractRequest,
    ExtractResponse,
    ExtractItem,
    ExtractLink,
    ExtractLinksOptions,
    ExtractHTML,
    ExtractHTMLOptions,
    ExtractBrand,
    ExtractBrandColors,
    ExtractBrandConfidence,
    ExtractBrandFont,
    ExtractBrandLogo,
    ExtractBrandOptions,
)
from octen.resources.extract import ExtractResource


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
def sample_extract_response():
    """A valid extract response payload exercising the full typed surface."""
    return {
        "code": 0,
        "msg": "success",
        "data": {
            "results": [
                {
                    "url": "https://example.com",
                    "status": "success",
                    "resolved_mode": "standard",
                    "title": "Example Domain",
                    "full_content": "Example Domain. This domain is for use in illustrative examples...",
                    "highlights": ["Example Domain"],
                    "time_published": "2023-01-01T00:00:00Z",
                    "time_last_crawled": "2024-05-01T00:00:00Z",
                    "favicon": "https://example.com/favicon.ico",
                    "cover_image": {"url": "https://example.com/cover.png"},
                    "images": [{"url": "https://example.com/img.png", "alt": "logo"}],
                    "videos": [],
                    "audio": [{"url": "https://example.com/clip.mp3"}],
                    "category": {"primary": "tech", "secondary": "reference"},
                    "page_structure": {"primary": "article", "secondary": "landing"},
                    "links": [
                        {
                            "url": "https://example.com/about",
                            "anchor_text": "About",
                            "is_external": False,
                        },
                        {
                            "url": "https://www.iana.org/domains/example",
                            "anchor_text": "More information...",
                            "is_external": True,
                        },
                    ],
                },
                {
                    "url": "https://broken.example",
                    "status": "failed",
                    "error_message": "Failed to fetch the URL",
                },
            ]
        },
        "meta": {
            "usage": {
                "total_urls": 2,
                "successful_urls": 1,
                "successful_by_mode": {"standard_urls": 1, "advanced_urls": 0},
            },
            "latency": 850,
            "warning": "",
        },
        "request_id": "req-abc-123",
    }


# -- Model validation tests ----------------------------------------------------

class TestExtractRequest:
    def test_basic_request(self):
        req = ExtractRequest(urls=["https://example.com"])
        assert req.urls == ["https://example.com"]
        assert req.format is None
        assert req.timeout is None

    def test_full_request(self):
        req = ExtractRequest(
            urls=["https://a.com", "https://b.com"],
            format="markdown",
            max_age_seconds=3600,
            query="machine learning",
            timeout=30,
            include_images=True,
            include_videos=False,
            include_audio=False,
        )
        assert len(req.urls) == 2
        assert req.format == "markdown"
        assert req.include_images is True

    def test_empty_urls_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=[])

    def test_too_many_urls_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=[f"https://example.com/{i}" for i in range(21)])

    def test_max_urls_boundary_accepted(self):
        req = ExtractRequest(urls=[f"https://example.com/{i}" for i in range(20)])
        assert len(req.urls) == 20

    def test_empty_url_string_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://example.com", ""])

    def test_url_too_long_rejected(self):
        long_url = "https://example.com/" + "x" * 2050
        with pytest.raises(ValidationError):
            ExtractRequest(urls=[long_url])

    def test_url_max_length_boundary_accepted(self):
        boundary_url = "https://example.com/" + "x" * (2048 - len("https://example.com/"))
        assert len(boundary_url) == 2048
        req = ExtractRequest(urls=[boundary_url])
        assert req.urls[0] == boundary_url

    def test_invalid_format_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], format="html")

    def test_format_text_accepted(self):
        assert ExtractRequest(urls=["https://a.com"], format="text").format == "text"

    def test_format_markdown_accepted(self):
        assert ExtractRequest(urls=["https://a.com"], format="markdown").format == "markdown"

    def test_query_too_long_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], query="x" * 501)

    def test_timeout_out_of_range_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], timeout=0)
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], timeout=61)

    def test_max_age_zero_allowed(self):
        req = ExtractRequest(urls=["https://a.com"], max_age_seconds=0)
        assert req.max_age_seconds == 0

    def test_max_age_negative_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], max_age_seconds=-1)

    def test_unknown_kwarg_rejected(self):
        """extra='forbid' on request models catches caller typos."""
        with pytest.raises(ValidationError) as excinfo:
            # Typo: 'url' instead of 'urls'
            ExtractRequest(url="https://a.com", urls=["https://a.com"])
        assert "url" in str(excinfo.value).lower()

    def test_typo_inculde_images_rejected(self):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], inculde_images=True)

    def test_mode_defaults_to_none_and_is_omitted(self):
        req = ExtractRequest(urls=["https://a.com"])
        assert req.mode is None
        assert req.include_links is None
        body = req.model_dump(exclude_none=True, mode="json")
        assert "mode" not in body
        assert "include_links" not in body

    @pytest.mark.parametrize("mode", ["standard", "advanced", "auto"])
    def test_mode_accepted(self, mode):
        assert ExtractRequest(urls=["https://a.com"], mode=mode).mode == mode

    @pytest.mark.parametrize("mode", ["fast", "Advanced", ""])
    def test_invalid_mode_rejected(self, mode):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], mode=mode)

    def test_include_links_empty_dict_kept_on_wire(self):
        """{} is meaningful (links on, server defaults) and must not be dropped."""
        req = ExtractRequest(urls=["https://a.com"], include_links={})
        assert isinstance(req.include_links, ExtractLinksOptions)
        assert req.model_dump(exclude_none=True, mode="json")["include_links"] == {}

    def test_include_links_dict_and_model_equivalent(self):
        a = ExtractRequest(
            urls=["https://a.com"],
            include_links={"scope": "prefer_external", "max_links": 50},
        )
        b = ExtractRequest(
            urls=["https://a.com"],
            include_links=ExtractLinksOptions(scope="prefer_external", max_links=50),
        )
        assert a.model_dump(exclude_none=True) == b.model_dump(exclude_none=True)
        assert a.model_dump(exclude_none=True)["include_links"] == {
            "scope": "prefer_external",
            "max_links": 50,
        }

    @pytest.mark.parametrize("max_links", [1, 200, 1000])
    def test_max_links_boundaries_accepted(self, max_links):
        assert ExtractLinksOptions(max_links=max_links).max_links == max_links

    @pytest.mark.parametrize("max_links", [0, -1, 1001])
    def test_max_links_out_of_range_rejected(self, max_links):
        with pytest.raises(ValidationError):
            ExtractLinksOptions(max_links=max_links)
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], include_links={"max_links": max_links})

    def test_include_links_none_subfield_omitted(self):
        req = ExtractRequest(
            urls=["https://a.com"], include_links={"scope": None, "max_links": 5}
        )
        assert req.model_dump(exclude_none=True, mode="json")["include_links"] == {
            "max_links": 5
        }

    def test_invalid_scope_rejected(self):
        with pytest.raises(ValidationError):
            ExtractLinksOptions(scope="internal_only")

    def test_include_links_unknown_key_rejected(self):
        with pytest.raises(ValidationError):
            ExtractLinksOptions(max_link=10)

    # include_html: docs.octen.ai/api-reference/extract; {} and a null type both mean raw.
    @pytest.mark.parametrize(
        "value, wire",
        [({}, {}), ({"type": "raw"}, {"type": "raw"}), ({"type": None}, {}),
         ({"type": "sanitized"}, {"type": "sanitized"}),
         (ExtractHTMLOptions(type="raw"), {"type": "raw"})],
    )
    def test_include_html_on_wire(self, value, wire):
        req = ExtractRequest(urls=["https://a.com"], include_html=value)
        assert isinstance(req.include_html, ExtractHTMLOptions)
        assert req.model_dump(exclude_none=True, mode="json")["include_html"] == wire

    def test_include_html_omitted_by_default(self):
        req = ExtractRequest(urls=["https://a.com"])
        assert "include_html" not in req.model_dump(exclude_none=True, mode="json")

    @pytest.mark.parametrize(
        "value", [True, False, "raw", {"type": "clean"}, {"type": "RAW"}, {"typ": "raw"}]
    )
    def test_include_html_invalid_rejected(self, value):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], include_html=value)

    # include_brand: an object without fields in docs.octen.ai/api-reference/extract, whose example sends {}.
    @pytest.mark.parametrize("value", [{}, ExtractBrandOptions()])
    def test_include_brand_on_wire(self, value):
        req = ExtractRequest(urls=["https://octen.ai/"], include_brand=value)
        assert isinstance(req.include_brand, ExtractBrandOptions)
        assert req.model_dump(exclude_none=True, mode="json") == {
            "urls": ["https://octen.ai/"],
            "include_brand": {},
        }

    def test_include_brand_omitted_by_default(self):
        req = ExtractRequest(urls=["https://a.com"])
        assert "include_brand" not in req.model_dump(exclude_none=True, mode="json")

    @pytest.mark.parametrize("value", [True, False, "all", [], {"logo": True}])
    def test_include_brand_invalid_rejected(self, value):
        with pytest.raises(ValidationError):
            ExtractRequest(urls=["https://a.com"], include_brand=value)


# -- Response parsing tests ----------------------------------------------------

class TestExtractResponse:
    def test_parse_basic(self, sample_extract_response):
        resp = ExtractResponse(**sample_extract_response)
        assert resp.code == 0
        assert resp.msg == "success"
        assert resp.request_id == "req-abc-123"
        assert len(resp.results) == 2

    def test_items_parsed(self, sample_extract_response):
        resp = ExtractResponse(**sample_extract_response)
        items = resp.items
        assert len(items) == 2
        assert all(isinstance(i, ExtractItem) for i in items)
        assert items[0].url == "https://example.com"
        assert items[0].status == "success"
        assert items[0].title == "Example Domain"
        assert items[1].status == "failed"
        assert items[1].error_message == "Failed to fetch the URL"

    def test_items_round_trip_full_surface(self, sample_extract_response):
        """End-to-end: dict → ExtractResponse.items → ExtractItem with all typed nested objects."""
        resp = ExtractResponse(**sample_extract_response)
        item = resp.items[0]
        assert item.highlights == ["Example Domain"]
        assert item.favicon == "https://example.com/favicon.ico"
        assert item.cover_image is not None
        assert item.cover_image.url == "https://example.com/cover.png"
        assert item.images == [{"url": "https://example.com/img.png", "alt": "logo"}]
        assert item.videos == []
        assert item.audio == [{"url": "https://example.com/clip.mp3"}]
        assert item.resolved_mode == "standard"
        assert all(isinstance(link, ExtractLink) for link in item.links)
        assert item.links[0].url == "https://example.com/about"
        assert item.links[0].anchor_text == "About"
        assert item.links[0].is_external is False
        assert item.links[1].is_external is True
        assert item.category is not None
        assert item.category.primary == "tech"
        assert item.category.secondary == "reference"
        assert item.page_structure is not None
        assert item.page_structure.primary == "article"

    def test_items_per_row_error_containment(self, sample_extract_response):
        """A single malformed row surfaces as OctenAPIError, not a silent kill."""
        bad = dict(sample_extract_response)
        bad["data"] = {"results": [{"url": "https://x.com"}]}  # missing required 'status'
        resp = ExtractResponse(**bad)
        # results stays accessible as raw dict (escape hatch)
        assert resp.results == [{"url": "https://x.com"}]
        with pytest.raises(OctenAPIError, match=r"results\[0\] malformed"):
            _ = resp.items

    def test_items_per_row_error_reports_correct_index(self, sample_extract_response):
        """Malformed row at index 7 must report [7], not [0] — pins f-string substitution."""
        good = {"url": "https://ok.com", "status": "success"}
        bad_row = {"url": "https://bad.com"}  # missing required 'status'
        bad = dict(sample_extract_response)
        bad["data"] = {"results": [good] * 7 + [bad_row] + [good] * 2}
        resp = ExtractResponse(**bad)
        with pytest.raises(OctenAPIError, match=r"results\[7\] malformed"):
            _ = resp.items

    def test_items_skips_non_dict_entries(self, sample_extract_response):
        bad = dict(sample_extract_response)
        bad["data"] = {
            "results": [
                None,
                {"url": "https://a.com", "status": "success"},
                "not-a-dict",
            ]
        }
        resp = ExtractResponse(**bad)
        items = resp.items
        assert len(items) == 1
        assert items[0].url == "https://a.com"

    def test_usage_properties(self, sample_extract_response):
        resp = ExtractResponse(**sample_extract_response)
        assert resp.total_urls == 2
        assert resp.successful_urls == 1
        assert resp.latency == 850
        assert resp.warning == ""

    def test_successful_by_mode_properties(self, sample_extract_response):
        resp = ExtractResponse(**sample_extract_response)
        assert resp.successful_by_mode == {"standard_urls": 1, "advanced_urls": 0}
        assert resp.standard_urls == 1
        assert resp.advanced_urls == 0

    def test_successful_by_mode_is_billing_not_resolved_mode(self):
        """The counters are read verbatim from meta, never derived from items."""
        resp = ExtractResponse(
            code=0, msg="ok",
            data={"results": [{"url": "https://a.com", "status": "success",
                               "resolved_mode": "standard"}]},
            meta={"usage": {"successful_by_mode": {"standard_urls": 0, "advanced_urls": 1}}},
        )
        assert resp.standard_urls == 0
        assert resp.advanced_urls == 1

    def test_successful_by_mode_missing_or_malformed(self):
        for usage in ({}, {"successful_by_mode": "n/a"}, {"successful_by_mode": {}}):
            resp = ExtractResponse(
                code=0, msg="ok", data={"results": []}, meta={"usage": usage}
            )
            assert resp.standard_urls is None
            assert resp.advanced_urls is None
        resp = ExtractResponse(code=0, msg="ok", data={"results": []}, meta={})
        assert resp.successful_by_mode is None
        assert resp.standard_urls is None
        assert resp.advanced_urls is None

    def test_usage_missing(self):
        resp = ExtractResponse(code=0, msg="ok", data={"results": []}, meta={})
        assert resp.usage is None
        assert resp.total_urls is None
        assert resp.successful_urls is None
        assert resp.latency is None
        assert resp.warning is None

    def test_usage_empty_dict(self):
        """meta.usage present but inner keys missing — each property still safe."""
        resp = ExtractResponse(
            code=0, msg="ok",
            data={"results": []},
            meta={"usage": {}, "latency": 100, "warning": "partial"},
        )
        assert resp.usage == {}
        assert resp.total_urls is None
        assert resp.successful_urls is None
        assert resp.latency == 100
        assert resp.warning == "partial"

    def test_meta_malformed_types_dont_crash(self):
        """meta entries with wrong types degrade to None instead of raising."""
        resp = ExtractResponse(
            code=0, msg="ok",
            data={"results": []},
            meta={"usage": "n/a", "latency": "fast", "warning": 42},
        )
        assert resp.usage is None
        assert resp.total_urls is None
        assert resp.latency is None
        assert resp.warning is None

    def test_results_missing(self):
        """data.results absent → empty list (not crash)."""
        resp = ExtractResponse(code=0, msg="ok", data={}, meta={})
        assert resp.results == []
        assert resp.items == []

    def test_request_id_omitted(self):
        resp = ExtractResponse(code=0, msg="ok", data={"results": []}, meta={})
        assert resp.request_id is None


# -- ExtractItem tests --------------------------------------------------------

class TestExtractItem:
    # A recorded production response (example.com, 2026-12-14) cut to its English text.
    def test_with_html(self):
        page = (
            '<!DOCTYPE html><html lang="en"><head><title>Example Domain</title></head>'
            '<body><p lang="en">This domain is for use in documentation examples'
            " without needing permission.</p></body></html>"
        )
        resp = ExtractResponse(
            code=0,
            msg="success",
            data={"results": [
                {"url": "https://example.com", "status": "success", "html": {"content": page}},
                {"url": "https://octen.ai/", "status": "success"},
            ]},
            meta={"warning": "No HTML available for https://octen.ai/"},
        )
        items = resp.items
        assert isinstance(items[0].html, ExtractHTML)
        assert items[0].html.content == page
        assert items[1].html is None
        assert resp.meta["warning"] == "No HTML available for https://octen.ai/"

    def test_html_without_content_still_parses(self):
        item = ExtractItem(url="https://a.com", status="success", html={})
        assert item.html is not None and item.html.content is None

    # The first brand is the response example of docs.octen.ai/api-reference/extract, with a link color of
    # its own because the example repeats the text color. The others hold the nulls the schema allows.
    def test_with_brand(self):
        sample = {
            "name": "Octen",
            "color_scheme": "dark",
            "logo": {"url": "https://octen.ai/_next/static/media/logo-white.690e48c0.svg"},
            "colors": {
                "primary": "#70F070", "secondary": None, "accent": "#60FF70",
                "background": "#080B12", "text": "#FFFFFF", "link": "#3366FF",
            },
            "fonts": [
                {"family": "DM Sans", "role": "body"},
                {"family": "Fraunces", "role": "heading"},
            ],
            "confidence": {"overall": "high"},
        }
        undetermined = {
            "name": None, "color_scheme": None, "logo": None,
            "colors": dict.fromkeys(sample["colors"]),
            "fonts": [{"family": "Inter", "role": None}],
            "confidence": {"overall": "low"},
        }
        warning = "No brand information detected for https://c.example/"
        resp = ExtractResponse(
            code=0,
            msg="success",
            data={"results": [
                {"url": "https://octen.ai/", "status": "success", "brand": sample},
                {"url": "https://a.example/", "status": "success", "brand": undetermined},
                {"url": "https://b.example/", "status": "success", "brand": {"fonts": []}},
                {"url": "https://c.example/", "status": "success"},
            ]},
            meta={"warning": warning},
        )
        full, nulls, sparse, absent = [item.brand for item in resp.items]

        assert isinstance(full, ExtractBrand)
        assert full.model_dump() == sample
        assert full.logo.url.endswith(".svg") and full.colors.link == "#3366FF"
        assert [(f.family, f.role) for f in full.fonts] == [("DM Sans", "body"), ("Fraunces", "heading")]
        assert full.confidence.overall == "high"

        assert nulls.model_dump() == undetermined
        assert nulls.name is None and nulls.logo is None and nulls.colors.primary is None
        assert sparse.fonts == [] and sparse.colors is None and sparse.confidence is None
        assert absent is None
        assert resp.warning == warning

    def test_brand_models_declare_every_documented_field(self):
        """Response models keep unknown keys, so only a comparison shows a field that is not declared."""
        snapshot = Path(__file__).parent / "data" / "openapi" / "openapi.json"
        schemas = json.loads(snapshot.read_text(encoding="utf-8"))["components"]["schemas"]
        brand = schemas["ExtractBrand"]["properties"]
        for model, documented in [
            (ExtractBrand, brand),
            (ExtractBrandLogo, brand["logo"]["properties"]),
            (ExtractBrandColors, brand["colors"]["properties"]),
            (ExtractBrandFont, brand["fonts"]["items"]["properties"]),
            (ExtractBrandConfidence, brand["confidence"]["properties"]),
        ]:
            assert set(model.model_fields) == set(documented), model.__name__

    def test_brand_models_are_exported(self):
        for name in ("ExtractBrandOptions", "ExtractBrand", "ExtractBrandLogo",
                     "ExtractBrandColors", "ExtractBrandFont", "ExtractBrandConfidence"):
            for package in (octen, octen.models):
                assert name in package.__all__, f"{package.__name__}.{name}"
                assert hasattr(package, name), f"{package.__name__}.{name}"

    def test_minimal_item(self):
        item = ExtractItem(url="https://a.com", status="success")
        assert item.url == "https://a.com"
        assert item.title is None
        assert item.highlights is None

    def test_status_literal_rejects_unknown(self):
        """status is Literal['success','failed'] — anything else fails."""
        with pytest.raises(ValidationError):
            ExtractItem(url="https://a.com", status="pending")

    def test_with_category(self):
        item = ExtractItem(
            url="https://a.com",
            status="success",
            category={"primary": "tech", "secondary": "ai"},
            page_structure={"primary": "article", "secondary": "blog"},
        )
        assert item.category.primary == "tech"
        assert item.page_structure.primary == "article"

    def test_with_media(self):
        item = ExtractItem(
            url="https://a.com",
            status="success",
            images=[{"url": "https://a.com/img.png"}],
            videos=[],
            audio=[{"url": "https://a.com/clip.mp3"}],
        )
        assert len(item.images) == 1
        assert item.videos == []
        assert len(item.audio) == 1

    def test_resolved_mode_absent_on_failure(self):
        item = ExtractItem(url="https://a.com", status="failed", error_message="x")
        assert item.resolved_mode is None
        assert item.links is None

    @pytest.mark.parametrize("mode", ["standard", "advanced"])
    def test_resolved_mode_accepted(self, mode):
        item = ExtractItem(url="https://a.com", status="success", resolved_mode=mode)
        assert item.resolved_mode == mode

    def test_resolved_mode_unknown_value_preserved(self):
        """A new server mode must not make .items raise for the whole batch."""
        item = ExtractItem(url="https://a.com", status="success", resolved_mode="premium")
        assert item.resolved_mode == "premium"
        resp = ExtractResponse(
            code=0, msg="ok",
            data={"results": [{"url": "https://a.com", "status": "success",
                               "resolved_mode": "premium"}]},
            meta={},
        )
        assert resp.items[0].resolved_mode == "premium"

    def test_link_minimal(self):
        link = ExtractLink(url="https://b.com")
        assert link.anchor_text is None
        assert link.is_external is None

    def test_link_without_url_does_not_break_the_batch(self):
        item = ExtractItem(
            url="https://a.com",
            status="success",
            links=[{"anchor_text": "no target"}, {"url": "https://b.com"}],
        )
        assert item.links[0].url is None
        assert item.links[1].url == "https://b.com"

    def test_with_cover_image(self):
        item = ExtractItem(
            url="https://a.com",
            status="success",
            cover_image={"url": "https://a.com/cover.png"},
        )
        assert item.cover_image is not None
        assert item.cover_image.url == "https://a.com/cover.png"


# -- Sync resource integration tests ------------------------------------------

class TestExtractResource:
    def test_extract_returns_response(self, mock_http_client, sample_extract_response):
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            response = client.extract.extract(
                urls=["https://example.com", "https://broken.example"],
            )

        assert isinstance(response, ExtractResponse)
        assert response.successful_urls == 1
        mock_http_client.request.assert_called_once()

    def test_extract_uses_post_method(self, mock_http_client, sample_extract_response):
        """Pin the HTTP method — regression to GET should fail this test."""
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client
            client.extract.extract(urls=["https://a.com"])

        call_kwargs = mock_http_client.request.call_args.kwargs
        assert call_kwargs["method"] == "POST"

    def test_simple_extract(self, mock_http_client, sample_extract_response):
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            response = client.extract.simple_extract("https://example.com")

        assert isinstance(response, ExtractResponse)
        assert response.successful_urls == 1  # Response flow check
        call_kwargs = mock_http_client.request.call_args.kwargs
        assert call_kwargs["json"]["urls"] == ["https://example.com"]

    def test_payload_includes_optional_fields(self, mock_http_client, sample_extract_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json, "endpoint": endpoint, **kw}) or sample_extract_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(
                urls=["https://a.com"],
                format="markdown",
                include_images=True,
                max_age_seconds=600,
                query="ai",
            )

        payload = captured.get("json", {})
        assert payload["urls"] == ["https://a.com"]
        assert payload["format"] == "markdown"
        assert payload["include_images"] is True
        assert payload["max_age_seconds"] == 600
        assert payload["query"] == "ai"
        assert captured["endpoint"] == "/extract"

    def test_request_timeout_plumbed_to_http_layer(self, mock_http_client, sample_extract_response):
        """request_timeout must reach HTTPClient.request(timeout=...), not the JSON body."""
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(urls=["https://a.com"], request_timeout=12.5)

        call_kwargs = mock_http_client.request.call_args.kwargs
        assert call_kwargs["timeout"] == 12.5
        # And body must NOT contain request_timeout (it's not a body field)
        assert "request_timeout" not in call_kwargs["json"]

    def test_body_timeout_distinct_from_request_timeout(self, mock_http_client, sample_extract_response):
        """timeout (upstream) goes in body; request_timeout (HTTP) goes in httpx call."""
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(
                urls=["https://a.com"],
                timeout=30,           # upstream fetch budget — goes in body
                request_timeout=90.0, # HTTP socket deadline — goes to httpx
            )

        call_kwargs = mock_http_client.request.call_args.kwargs
        assert call_kwargs["json"]["timeout"] == 30
        assert call_kwargs["timeout"] == 90.0

    def test_none_params_excluded_from_payload(self, mock_http_client, sample_extract_response):
        captured = {}
        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_extract_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(urls=["https://a.com"])

        payload = captured.get("json", {})
        assert "format" not in payload
        assert "include_images" not in payload
        assert "query" not in payload
        assert "timeout" not in payload
        # No client-side default for mode: omitted means server "standard".
        assert "mode" not in payload
        assert "include_links" not in payload
        assert "include_html" not in payload
        assert "include_brand" not in payload

    def test_mode_and_include_links_on_wire(self, mock_http_client, sample_extract_response):
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(
                urls=["https://a.com"],
                mode="auto",
                timeout=60,
                include_links={"scope": "prefer_external", "max_links": 10},
                request_timeout=90.0,
            )

        call_kwargs = mock_http_client.request.call_args.kwargs
        assert call_kwargs["json"]["mode"] == "auto"
        assert call_kwargs["json"]["timeout"] == 60
        assert call_kwargs["json"]["include_links"] == {
            "scope": "prefer_external",
            "max_links": 10,
        }
        assert call_kwargs["timeout"] == 90.0

    def test_include_html_on_wire(self, mock_http_client, sample_extract_response):
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(urls=["https://a.com"], include_html={"type": "raw"})

        assert mock_http_client.request.call_args.kwargs["json"]["include_html"] == {"type": "raw"}

    def test_include_brand_reaches_the_request(self, mock_http_client, sample_extract_response):
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client

            client.extract.extract(urls=["https://octen.ai/"], include_brand={}, timeout=60)

        assert mock_http_client.request.call_args.kwargs["json"] == {
            "urls": ["https://octen.ai/"],
            "timeout": 60,
            "include_brand": {},
        }

    def test_include_links_model_on_wire(self, mock_http_client, sample_extract_response):
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client
            client.extract.extract(urls=["https://a.com"], include_links=ExtractLinksOptions())

        assert mock_http_client.request.call_args.kwargs["json"]["include_links"] == {}

    def test_request_timeout_still_binds_positionally(
        self, mock_http_client, sample_extract_response
    ):
        """mode/include_links were appended, so the 9th positional is unchanged."""
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client
            client.extract.extract(
                ["https://a.com"], None, None, None, None, None, None, None, 12.0
            )

        call_kwargs = mock_http_client.request.call_args.kwargs
        assert call_kwargs["timeout"] == 12.0
        assert "mode" not in call_kwargs["json"]

    def test_include_html_still_binds_positionally(
        self, mock_http_client, sample_extract_response
    ):
        """include_brand was appended, so the 12th positional is unchanged."""
        mock_http_client.request.return_value = sample_extract_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.extract._client = mock_http_client
            client.extract.extract(["https://a.com"], *[None] * 10, {"type": "raw"})

        assert mock_http_client.request.call_args.kwargs["json"] == {
            "urls": ["https://a.com"],
            "include_html": {"type": "raw"},
        }


# -- Async resource integration tests ----------------------------------------

class TestExtractSignatureParity:
    @pytest.mark.parametrize("name", ["extract", "simple_extract"])
    def test_async_signature_matches_sync(self, name):
        sync_sig = inspect.signature(getattr(ExtractResource, name))
        async_sig = inspect.signature(getattr(AsyncExtractResource, name))

        assert list(async_sig.parameters) == list(sync_sig.parameters)
        for param, sync_param in sync_sig.parameters.items():
            assert async_sig.parameters[param].default == sync_param.default
            assert async_sig.parameters[param].annotation == sync_param.annotation


class TestAsyncExtractResource:
    @pytest.mark.asyncio
    async def test_async_extract_returns_response(self, mock_async_http_client, sample_extract_response):
        mock_async_http_client.request.return_value = sample_extract_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.extract._client = mock_async_http_client

            response = await client.extract.extract(
                urls=["https://example.com", "https://broken.example"],
            )

        assert isinstance(response, ExtractResponse)
        assert response.successful_urls == 1
        mock_async_http_client.request.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_async_payload_and_timeouts(self, mock_async_http_client, sample_extract_response):
        """Async path: body carries `timeout`; HTTP call carries `request_timeout`."""
        mock_async_http_client.request.return_value = sample_extract_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.extract._client = mock_async_http_client

            await client.extract.extract(
                urls=["https://a.com"],
                format="markdown",
                timeout=30,
                request_timeout=90.0,
                include_images=True,
            )

        call_kwargs = mock_async_http_client.request.call_args.kwargs
        assert call_kwargs["method"] == "POST"
        assert call_kwargs["endpoint"] == "/extract"
        assert call_kwargs["json"]["urls"] == ["https://a.com"]
        assert call_kwargs["json"]["format"] == "markdown"
        assert call_kwargs["json"]["timeout"] == 30
        assert call_kwargs["json"]["include_images"] is True
        assert call_kwargs["timeout"] == 90.0

    @pytest.mark.asyncio
    async def test_async_mode_and_include_links_on_wire(
        self, mock_async_http_client, sample_extract_response
    ):
        mock_async_http_client.request.return_value = sample_extract_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.extract._client = mock_async_http_client

            response = await client.extract.extract(
                urls=["https://a.com"],
                mode="advanced",
                include_links={},
            )
            await client.extract.extract(urls=["https://a.com"])

        first, second = mock_async_http_client.request.call_args_list
        assert first.kwargs["json"]["mode"] == "advanced"
        assert first.kwargs["json"]["include_links"] == {}
        assert "mode" not in second.kwargs["json"]
        assert "include_links" not in second.kwargs["json"]
        assert response.items[0].resolved_mode == "standard"

    @pytest.mark.asyncio
    async def test_async_simple_extract(self, mock_async_http_client, sample_extract_response):
        mock_async_http_client.request.return_value = sample_extract_response

        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.extract._client = mock_async_http_client

            response = await client.extract.simple_extract("https://example.com")

        assert isinstance(response, ExtractResponse)
        call_kwargs = mock_async_http_client.request.call_args.kwargs
        assert call_kwargs["json"]["urls"] == ["https://example.com"]

    @pytest.mark.asyncio
    async def test_async_rejects_typo_kwarg(self, mock_async_http_client, sample_extract_response):
        """Explicit signature now means a typo'd kwarg fails fast as TypeError, not silent."""
        async with AsyncOcten(api_key="octen-test-key") as client:
            client._http_client = mock_async_http_client
            client.extract._client = mock_async_http_client

            with pytest.raises(TypeError):
                # Typo: 'url' instead of 'urls' — old *args/**kwargs version
                # would have collapsed this into a confusing "urls is required"
                # ValidationError. Now it fails at the signature.
                await client.extract.extract(url="https://a.com")


# -- Client init env-var contract tests --------------------------------------

class TestClientApiKey:
    def test_env_var_fallback_when_api_key_omitted(self, monkeypatch):
        """Omitting api_key reads from OCTEN_API_KEY."""
        monkeypatch.setenv("OCTEN_API_KEY", "sk-from-env")
        client = Octen()
        try:
            assert client._http_client.api_key == "sk-from-env"
        finally:
            client.close()

    def test_explicit_empty_does_not_fall_back_to_env(self, monkeypatch):
        """api_key='' is treated as 'explicit no key' — must NOT fall back."""
        from octen.core.exceptions import OctenAuthenticationError

        monkeypatch.setenv("OCTEN_API_KEY", "sk-from-env-should-be-ignored")
        with pytest.raises(OctenAuthenticationError):
            Octen(api_key="")

    def test_explicit_api_key_wins_over_env(self, monkeypatch):
        monkeypatch.setenv("OCTEN_API_KEY", "sk-env")
        client = Octen(api_key="sk-explicit")
        try:
            assert client._http_client.api_key == "sk-explicit"
        finally:
            client.close()


# -- Async client env-var contract (mirror of TestClientApiKey) --------------

class TestAsyncClientApiKey:
    """Pin the AsyncOcten api_key contract symmetric to the sync version.

    A divergence between sync and async (e.g. async accepting empty string
    while sync rejects) would otherwise ship undetected.
    """

    @pytest.mark.asyncio
    async def test_env_var_fallback_when_api_key_omitted(self, monkeypatch):
        monkeypatch.setenv("OCTEN_API_KEY", "sk-from-env")
        client = AsyncOcten()
        try:
            assert client._http_client.api_key == "sk-from-env"
        finally:
            await client.close()

    @pytest.mark.asyncio
    async def test_explicit_empty_does_not_fall_back_to_env(self, monkeypatch):
        from octen.core.exceptions import OctenAuthenticationError

        monkeypatch.setenv("OCTEN_API_KEY", "sk-from-env-should-be-ignored")
        with pytest.raises(OctenAuthenticationError):
            AsyncOcten(api_key="")

    @pytest.mark.asyncio
    async def test_explicit_api_key_wins_over_env(self, monkeypatch):
        monkeypatch.setenv("OCTEN_API_KEY", "sk-env")
        client = AsyncOcten(api_key="sk-explicit")
        try:
            assert client._http_client.api_key == "sk-explicit"
        finally:
            await client.close()
