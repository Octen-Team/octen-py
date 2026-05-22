"""Unit tests for the VL Embedding resource and models"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from pydantic import ValidationError

from octen import Octen, AsyncOcten
from octen.core.exceptions import OctenAPIError, OctenValidationError
from octen.core.http_client import HTTPClient
from octen.core.async_http_client import AsyncHTTPClient
from octen.models import (
    VLEmbeddingContent,
    VLEmbeddingInput,
    VLEmbeddingRequest,
    VLEmbeddingResult,
    VLEmbeddingUsage,
    VLEmbeddingResponse,
)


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
def sample_fusion_response():
    """Fusion-mode response: a single fused vector."""
    return {
        "code": 0,
        "msg": "success",
        "request_id": "a7b8c9d0-e1f2-3456-abcd-789012345678",
        "data": {
            "results": [
                {
                    "index": 0,
                    "embedding": [0.0156, -0.0298, 0.0411],
                    "type": "fusion",
                }
            ],
            "model": "octen-vl-embedding-large",
        },
        "meta": {
            "usage": {
                "input_tokens": 6814,
                "text_tokens": 18,
                "image_tokens": 6796,
                "image_count": 2,
                "duration": 22,
            },
            "warning": None,
        },
    }


@pytest.fixture
def sample_independent_response():
    """Independent-mode response: one vector per element."""
    return {
        "code": 0,
        "msg": "success",
        "request_id": "a7b8c9d0-e1f2-3456-abcd-789012345678",
        "data": {
            "results": [
                {"index": 0, "embedding": [0.0234, -0.0167, 0.0389], "type": "vl"},
                {"index": 1, "embedding": [-0.0312, 0.0445, 0.0178], "type": "vl"},
            ],
            "model": "octen-vl-embedding",
        },
        "meta": {
            "usage": {
                "input_tokens": 5000,
                "text_tokens": 0,
                "image_tokens": 5000,
                "image_count": 2,
                "duration": 0,
            },
            "warning": None,
        },
    }


# -- Content model -------------------------------------------------------------

class TestVLEmbeddingContent:
    def test_text_only(self):
        c = VLEmbeddingContent(text="hello")
        assert c.text == "hello"
        assert c.image is None
        assert c.video is None

    def test_image_only(self):
        c = VLEmbeddingContent(image="https://example.com/cat.jpg")
        assert c.image == "https://example.com/cat.jpg"

    def test_video_only(self):
        c = VLEmbeddingContent(video="https://example.com/clip.mp4")
        assert c.video == "https://example.com/clip.mp4"

    def test_none_raises(self):
        with pytest.raises(ValidationError, match="exactly one"):
            VLEmbeddingContent()

    def test_multiple_raises(self):
        with pytest.raises(ValidationError, match="exactly one"):
            VLEmbeddingContent(text="t", image="https://example.com/x.jpg")

    def test_unknown_kwarg_rejected(self):
        # OctenRequestModel forbids extras; caller typos should fail fast.
        with pytest.raises(ValidationError):
            VLEmbeddingContent(txet="typo")

    def test_empty_string_rejected(self):
        """Empty strings count as 'not provided' — server would 400 on a 0-token entry."""
        with pytest.raises(ValidationError, match="exactly one"):
            VLEmbeddingContent(text="")
        with pytest.raises(ValidationError, match="exactly one"):
            VLEmbeddingContent(image="")


# -- Request model -------------------------------------------------------------

class TestVLEmbeddingRequest:
    def _input(self, *items):
        return VLEmbeddingInput(contents=[VLEmbeddingContent(**i) for i in items])

    def test_minimal_text_request(self):
        req = VLEmbeddingRequest(
            model="octen-vl-embedding",
            input=self._input({"text": "hi"}),
        )
        assert req.model == "octen-vl-embedding"
        assert len(req.input.contents) == 1

    def test_invalid_model_rejected(self):
        with pytest.raises(ValidationError, match="model must be one of"):
            VLEmbeddingRequest(
                model="not-a-model",
                input=self._input({"text": "hi"}),
            )

    def test_too_many_images_rejected(self):
        with pytest.raises(ValidationError, match="at most 5 images"):
            VLEmbeddingRequest(
                model="octen-vl-embedding",
                input=self._input(*[{"image": f"u{i}"} for i in range(6)]),
            )

    def test_too_many_videos_rejected(self):
        with pytest.raises(ValidationError, match="at most 1 video"):
            VLEmbeddingRequest(
                model="octen-vl-embedding",
                input=self._input({"video": "v1"}, {"video": "v2"}),
            )

    def test_too_many_contents_rejected(self):
        # 21 text entries — exceeds the 20-item cap on contents.
        items = [{"text": f"t{i}"} for i in range(21)]
        with pytest.raises(ValidationError):
            VLEmbeddingRequest(
                model="octen-vl-embedding",
                input=self._input(*items),
            )

    def test_dimension_exceeds_model_cap_rejected(self):
        # octen-vl-embedding caps at 2048; large caps at 4096.
        with pytest.raises(ValidationError, match="dimension must be"):
            VLEmbeddingRequest(
                model="octen-vl-embedding",
                input=self._input({"text": "hi"}),
                dimension=3000,
            )

    def test_dimension_within_large_cap(self):
        req = VLEmbeddingRequest(
            model="octen-vl-embedding-large",
            input=self._input({"text": "hi"}),
            dimension=4096,
        )
        assert req.dimension == 4096

    def test_fps_out_of_range_rejected(self):
        with pytest.raises(ValidationError):
            VLEmbeddingRequest(
                model="octen-vl-embedding",
                input=self._input({"text": "hi"}),
                fps=1.5,
            )

    def test_unknown_kwarg_rejected(self):
        with pytest.raises(ValidationError):
            VLEmbeddingRequest(
                model="octen-vl-embedding",
                input=self._input({"text": "hi"}),
                enabled_fusion=True,  # typo: enable_fusion
            )


# -- Response model ------------------------------------------------------------

class TestVLEmbeddingResponse:
    def test_fusion_response_parse(self, sample_fusion_response):
        resp = VLEmbeddingResponse(**sample_fusion_response)
        assert resp.code == 0
        assert resp.msg == "success"
        assert resp.model == "octen-vl-embedding-large"
        assert resp.request_id.startswith("a7b8c9d0")
        items = resp.items
        assert len(items) == 1
        assert items[0].type == "fusion"
        assert items[0].dimension == 3
        assert resp.get_first_embedding() == [0.0156, -0.0298, 0.0411]

    def test_independent_response_parse(self, sample_independent_response):
        resp = VLEmbeddingResponse(**sample_independent_response)
        items = resp.items
        assert len(items) == 2
        assert all(it.type == "vl" for it in items)
        assert resp.get_embeddings() == [
            [0.0234, -0.0167, 0.0389],
            [-0.0312, 0.0445, 0.0178],
        ]

    def test_usage_parsed(self, sample_fusion_response):
        resp = VLEmbeddingResponse(**sample_fusion_response)
        usage = resp.usage
        assert isinstance(usage, VLEmbeddingUsage)
        assert usage.input_tokens == 6814
        assert usage.text_tokens == 18
        assert usage.image_tokens == 6796
        assert usage.image_count == 2
        assert usage.duration == 22

    def test_warning_none(self, sample_fusion_response):
        resp = VLEmbeddingResponse(**sample_fusion_response)
        assert resp.warning is None

    def test_empty_results(self):
        resp = VLEmbeddingResponse(
            code=0, msg="success", data={"results": []}, meta={}
        )
        assert resp.items == []
        assert resp.get_embeddings() == []
        assert resp.get_first_embedding() is None

    def test_malformed_row_raises(self):
        resp = VLEmbeddingResponse(
            code=0,
            msg="success",
            data={"results": [{"index": 0, "embedding": [0.1], "type": "not-a-type"}]},
            meta={},
        )
        with pytest.raises(OctenAPIError, match="malformed"):
            _ = resp.items

    def test_non_dict_row_raises(self):
        """Non-dict rows surface as OctenAPIError so index alignment is never silently lost."""
        resp = VLEmbeddingResponse(
            code=0,
            msg="success",
            data={"results": [None, {"index": 0, "embedding": [0.1], "type": "vl"}]},
            meta={},
        )
        with pytest.raises(OctenAPIError, match="expected object"):
            _ = resp.items

    def test_results_non_list_raises(self):
        """data.results present but non-list raises rather than silently coercing to []."""
        resp = VLEmbeddingResponse(
            code=0, msg="ok", data={"results": "oops"}, meta={}
        )
        with pytest.raises(OctenAPIError, match="expected list"):
            _ = resp.results

    def test_code_nonzero_raises(self):
        """200-with-non-zero-code cannot slip through as silent success."""
        with pytest.raises(OctenAPIError, match="non-zero code"):
            VLEmbeddingResponse(
                code=500, msg="internal error", data={"results": []}, meta={}
            )

    def test_usage_drift_raises(self):
        """Malformed meta.usage raises OctenAPIError with request_id for log correlation."""
        resp = VLEmbeddingResponse(
            code=0,
            msg="ok",
            data={"results": []},
            meta={"usage": "not-a-dict"},
            request_id="rid-1",
        )
        with pytest.raises(OctenAPIError) as ei:
            _ = resp.usage
        assert ei.value.request_id == "rid-1"

    def test_usage_absent_returns_none(self):
        resp = VLEmbeddingResponse(
            code=0, msg="ok", data={"results": []}, meta={}
        )
        assert resp.usage is None

    def test_get_embeddings_uses_items(self):
        """get_embeddings now reads from validated items, not raw dicts."""
        resp = VLEmbeddingResponse(
            code=0,
            msg="ok",
            data={"results": [
                {"index": 0, "embedding": [0.1, 0.2], "type": "vl"},
                {"index": 1, "embedding": [0.3, 0.4], "type": "vl"},
            ]},
            meta={},
        )
        assert resp.get_embeddings() == [[0.1, 0.2], [0.3, 0.4]]


# -- Resource integration tests ------------------------------------------------

class TestVLEmbeddingResource:
    def test_create_text_only(self, mock_http_client, sample_fusion_response):
        mock_http_client.request.return_value = sample_fusion_response
        client = Octen.__new__(Octen)
        client._http_client = mock_http_client
        from octen.resources.vl_embedding import VLEmbeddingResource
        client.vl_embedding = VLEmbeddingResource(mock_http_client)

        response = client.vl_embedding.create(
            model="octen-vl-embedding",
            contents=[{"text": "What is multimodal vector search?"}],
        )

        mock_http_client.request.assert_called_once()
        _, kwargs = mock_http_client.request.call_args
        assert kwargs["method"] == "POST"
        assert kwargs["endpoint"] == "/vl-embedding"
        payload = kwargs["json"]
        assert payload["model"] == "octen-vl-embedding"
        assert payload["input"]["contents"] == [{"text": "What is multimodal vector search?"}]
        assert "enable_fusion" not in payload  # None → excluded
        assert isinstance(response, VLEmbeddingResponse)

    def test_create_fusion_multimodal(self, mock_http_client, sample_fusion_response):
        mock_http_client.request.return_value = sample_fusion_response
        from octen.resources.vl_embedding import VLEmbeddingResource
        resource = VLEmbeddingResource(mock_http_client)

        resource.create(
            model="octen-vl-embedding-large",
            contents=[
                {"text": "Outdoor tent"},
                {"image": "https://example.com/tent.jpg"},
                {"video": "https://example.com/tent.mp4"},
            ],
            enable_fusion=True,
            dimension=2048,
            fps=0.3,
            instruct="Represent the outdoor product for retrieval",
        )

        _, kwargs = mock_http_client.request.call_args
        payload = kwargs["json"]
        assert payload["enable_fusion"] is True
        assert payload["dimension"] == 2048
        assert payload["fps"] == 0.3
        assert payload["instruct"] == "Represent the outdoor product for retrieval"
        assert len(payload["input"]["contents"]) == 3

    def test_create_accepts_content_objects(self, mock_http_client, sample_independent_response):
        mock_http_client.request.return_value = sample_independent_response
        from octen.resources.vl_embedding import VLEmbeddingResource
        resource = VLEmbeddingResource(mock_http_client)

        resource.create(
            model="octen-vl-embedding",
            contents=[
                VLEmbeddingContent(image="https://example.com/p1.jpg"),
                VLEmbeddingContent(image="https://example.com/p2.jpg"),
            ],
            enable_fusion=False,
        )

        _, kwargs = mock_http_client.request.call_args
        assert kwargs["json"]["enable_fusion"] is False
        assert len(kwargs["json"]["input"]["contents"]) == 2

    def test_create_validation_failure_does_not_call_http(self, mock_http_client):
        """Resource wraps Pydantic errors into OctenValidationError per docstring contract."""
        from octen.resources.vl_embedding import VLEmbeddingResource
        resource = VLEmbeddingResource(mock_http_client)
        with pytest.raises(OctenValidationError):
            resource.create(
                model="octen-vl-embedding",
                contents=[{"text": "ok"}],
                dimension=99999,  # exceeds 2048
            )
        mock_http_client.request.assert_not_called()

    def test_create_rejects_invalid_content_type(self, mock_http_client):
        """Non-dict / non-VLEmbeddingContent items raise OctenValidationError, not TypeError."""
        from octen.resources.vl_embedding import VLEmbeddingResource
        resource = VLEmbeddingResource(mock_http_client)
        with pytest.raises(OctenValidationError, match="must be VLEmbeddingContent or dict"):
            resource.create(model="octen-vl-embedding", contents=["nope"])
        mock_http_client.request.assert_not_called()

    def test_create_rejects_bad_dict_content(self, mock_http_client):
        """A dict with multiple modalities raises OctenValidationError."""
        from octen.resources.vl_embedding import VLEmbeddingResource
        resource = VLEmbeddingResource(mock_http_client)
        with pytest.raises(OctenValidationError, match="contents\\[0\\] failed validation"):
            resource.create(
                model="octen-vl-embedding",
                contents=[{"text": "t", "image": "https://x.example/i.jpg"}],
            )
        mock_http_client.request.assert_not_called()

    def test_dimension_boundary_equal_passes_base(self, mock_http_client, sample_fusion_response):
        """dimension=2048 exactly at base-model cap passes."""
        mock_http_client.request.return_value = sample_fusion_response
        from octen.resources.vl_embedding import VLEmbeddingResource
        VLEmbeddingResource(mock_http_client).create(
            model="octen-vl-embedding",
            contents=[{"text": "ok"}],
            dimension=2048,
        )

    def test_dimension_boundary_one_over_base_fails(self, mock_http_client):
        from octen.resources.vl_embedding import VLEmbeddingResource
        with pytest.raises(OctenValidationError):
            VLEmbeddingResource(mock_http_client).create(
                model="octen-vl-embedding",
                contents=[{"text": "ok"}],
                dimension=2049,
            )

    def test_dimension_boundary_one_over_large_fails(self, mock_http_client):
        from octen.resources.vl_embedding import VLEmbeddingResource
        with pytest.raises(OctenValidationError):
            VLEmbeddingResource(mock_http_client).create(
                model="octen-vl-embedding-large",
                contents=[{"text": "ok"}],
                dimension=4097,
            )


class TestAsyncVLEmbeddingResource:
    @pytest.mark.asyncio
    async def test_async_create(self, mock_async_http_client, sample_fusion_response):
        mock_async_http_client.request.return_value = sample_fusion_response
        from octen.async_client import AsyncVLEmbeddingResource
        resource = AsyncVLEmbeddingResource(mock_async_http_client)

        response = await resource.create(
            model="octen-vl-embedding-large",
            contents=[{"text": "hi"}],
            enable_fusion=True,
        )

        mock_async_http_client.request.assert_awaited_once()
        assert isinstance(response, VLEmbeddingResponse)
        assert response.model == "octen-vl-embedding-large"

    @pytest.mark.asyncio
    async def test_async_fusion_multimodal_payload(self, mock_async_http_client, sample_fusion_response):
        """Mirror sync test_create_fusion_multimodal — all kwargs round-trip into JSON."""
        mock_async_http_client.request.return_value = sample_fusion_response
        from octen.async_client import AsyncVLEmbeddingResource
        resource = AsyncVLEmbeddingResource(mock_async_http_client)

        await resource.create(
            model="octen-vl-embedding-large",
            contents=[
                {"text": "Outdoor tent"},
                {"image": "https://example.com/tent.jpg"},
                {"video": "https://example.com/tent.mp4"},
            ],
            enable_fusion=True,
            dimension=2048,
            fps=0.3,
            instruct="Represent the outdoor product for retrieval",
        )

        _, kwargs = mock_async_http_client.request.call_args
        payload = kwargs["json"]
        assert payload["enable_fusion"] is True
        assert payload["dimension"] == 2048
        assert payload["fps"] == 0.3
        assert payload["instruct"] == "Represent the outdoor product for retrieval"
        assert len(payload["input"]["contents"]) == 3

    @pytest.mark.asyncio
    async def test_async_accepts_content_objects(self, mock_async_http_client, sample_independent_response):
        """Mirror sync test_create_accepts_content_objects."""
        mock_async_http_client.request.return_value = sample_independent_response
        from octen.async_client import AsyncVLEmbeddingResource
        resource = AsyncVLEmbeddingResource(mock_async_http_client)

        await resource.create(
            model="octen-vl-embedding",
            contents=[
                VLEmbeddingContent(image="https://example.com/p1.jpg"),
                VLEmbeddingContent(image="https://example.com/p2.jpg"),
            ],
            enable_fusion=False,
        )

        _, kwargs = mock_async_http_client.request.call_args
        assert kwargs["json"]["enable_fusion"] is False
        assert len(kwargs["json"]["input"]["contents"]) == 2

    @pytest.mark.asyncio
    async def test_async_validation_failure_does_not_call_http(self, mock_async_http_client):
        """Mirror sync test_create_validation_failure_does_not_call_http — critical async parity."""
        from octen.async_client import AsyncVLEmbeddingResource
        resource = AsyncVLEmbeddingResource(mock_async_http_client)
        with pytest.raises(OctenValidationError):
            await resource.create(
                model="octen-vl-embedding",
                contents=[{"text": "ok"}],
                dimension=99999,
            )
        mock_async_http_client.request.assert_not_called()


# -- Client wiring -------------------------------------------------------------

def test_client_exposes_vl_embedding(monkeypatch):
    monkeypatch.setenv("OCTEN_API_KEY", "test-key")
    client = Octen()
    try:
        from octen.resources.vl_embedding import VLEmbeddingResource
        assert isinstance(client.vl_embedding, VLEmbeddingResource)
    finally:
        client.close()


def test_async_client_exposes_vl_embedding(monkeypatch):
    monkeypatch.setenv("OCTEN_API_KEY", "test-key")
    client = AsyncOcten()
    from octen.async_client import AsyncVLEmbeddingResource
    assert isinstance(client.vl_embedding, AsyncVLEmbeddingResource)
