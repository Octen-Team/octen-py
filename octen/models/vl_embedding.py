"""VL (Vision-Language) Embedding API data models"""

from typing import Optional, List, Dict, Any, Literal
from pydantic import Field, field_validator, model_validator
from .base import OctenBaseModel, OctenRequestModel
from ..core.exceptions import OctenAPIError
from ..utils.constants import (
    VL_EMBEDDING_MODELS,
    VL_EMBEDDING_MAX_DIMENSION,
    VL_EMBEDDING_MAX_CONTENTS,
    VL_EMBEDDING_MAX_IMAGES,
    VL_EMBEDDING_MAX_VIDEOS,
)


class VLEmbeddingContent(OctenRequestModel):
    """A single multimodal content element.

    Exactly one of ``text``, ``image``, or ``video`` must be set to a
    non-empty string. Images accept a URL or a Base64-encoded string;
    videos accept a URL only. The validator enforces the exactly-one
    constraint at construction time so caller mistakes fail fast at the
    SDK boundary.

    The size/format limits below are enforced server-side and documented
    here as a reference; the SDK does not pre-validate byte size or MIME.

    Attributes:
        text: Text input (max 32,000 tokens).
        image: Image URL or base64 string (max 5MB; JPEG/PNG/WEBP/BMP/TIFF/ICO/DIB/ICNS/SGI).
        video: Video URL (max 50MB; MP4/AVI/MOV).
    """

    text: Optional[str] = Field(None, description="Text input")
    image: Optional[str] = Field(None, description="Image URL or base64 string")
    video: Optional[str] = Field(None, description="Video URL")

    @model_validator(mode="after")
    def validate_exactly_one(self) -> "VLEmbeddingContent":
        """Require exactly one of text/image/video to be a non-empty string."""
        provided = [
            name for name in ("text", "image", "video")
            if getattr(self, name) not in (None, "")
        ]
        if len(provided) == 0:
            raise ValueError(
                "VLEmbeddingContent must set exactly one of text/image/video "
                "to a non-empty string"
            )
        if len(provided) > 1:
            raise ValueError(
                f"VLEmbeddingContent must set exactly one of text/image/video, "
                f"got {len(provided)}: {provided}"
            )
        return self


class VLEmbeddingInput(OctenRequestModel):
    """Wrapper for the multimodal content array.

    Owns the per-modality invariants — ≤ 20 total elements, ≤ 5 images,
    ≤ 1 video — because they are properties of the contents list itself
    and not of any wider request field. Pushing them down here keeps
    `VLEmbeddingRequest` focused on truly cross-field invariants (the
    `dimension` ↔ `model` cap).

    Attributes:
        contents: List of content elements (1-20).
    """

    contents: List[VLEmbeddingContent] = Field(
        ...,
        min_length=1,
        max_length=VL_EMBEDDING_MAX_CONTENTS,
        description=f"Content elements (1-{VL_EMBEDDING_MAX_CONTENTS})",
    )

    @model_validator(mode="after")
    def validate_modality_counts(self) -> "VLEmbeddingInput":
        """Enforce ≤ 5 images and ≤ 1 video across the contents list."""
        image_count = sum(1 for c in self.contents if c.image is not None)
        video_count = sum(1 for c in self.contents if c.video is not None)
        if image_count > VL_EMBEDDING_MAX_IMAGES:
            raise ValueError(
                f"contents may contain at most {VL_EMBEDDING_MAX_IMAGES} images, "
                f"got {image_count}"
            )
        if video_count > VL_EMBEDDING_MAX_VIDEOS:
            raise ValueError(
                f"contents may contain at most {VL_EMBEDDING_MAX_VIDEOS} video, "
                f"got {video_count}"
            )
        return self


class VLEmbeddingRequest(OctenRequestModel):
    """VL Embedding API request model.

    Enforces the cross-field ``dimension`` ↔ ``model`` cap (2048 for
    ``octen-vl-embedding``, 4096 for ``octen-vl-embedding-large``).
    Per-modality count caps live on :class:`VLEmbeddingInput`. Unknown
    kwargs raise ``ValidationError`` at construction (typo guard).

    Default-value semantics: ``enable_fusion`` / ``fps`` / ``instruct``
    default to ``None`` in the SDK. The resource layer uses
    ``exclude_none=True`` so omitted values are not sent on the wire —
    the server applies its own defaults (server-side: ``enable_fusion=false``,
    ``fps=1``, ``instruct="Represent the user's input."``).

    Attributes:
        model: Embedding model (``octen-vl-embedding`` / ``octen-vl-embedding-large``).
        input: Multimodal content wrapper.
        enable_fusion: When True, return a single fused vector across all
            contents; when False, return one vector per content. Omitted →
            server default (``False``).
        dimension: Output dimensionality. Defaults to the model's max when omitted.
        fps: Video frame sampling density (0-1). Omitted → server default (``1``).
        instruct: Custom task description. Omitted → server default
            (``"Represent the user's input."``).
    """

    model: str = Field(..., description="VL embedding model")
    input: VLEmbeddingInput = Field(..., description="Multimodal content")
    enable_fusion: Optional[bool] = Field(
        None,
        description="Fuse contents into a single vector (omit for server default = False)",
    )
    dimension: Optional[int] = Field(
        None,
        ge=1,
        description="Output vector dimension (model-dependent max)",
    )
    fps: Optional[float] = Field(
        None,
        ge=0,
        le=1,
        description="Video frame sampling density (0-1; omit for server default = 1)",
    )
    instruct: Optional[str] = Field(
        None,
        description="Custom task description",
    )

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        """Validate model is one of the known VL embedding models."""
        valid = set(VL_EMBEDDING_MODELS.values())
        if v not in valid:
            raise ValueError(f"model must be one of {sorted(valid)}")
        return v

    @model_validator(mode="after")
    def validate_dimension_against_model(self) -> "VLEmbeddingRequest":
        """Cap ``dimension`` against the model's documented maximum.

        Uses ``[self.model]`` (not ``.get``) so a missing constants entry
        surfaces loudly instead of silently disabling the cap.
        """
        if self.dimension is not None:
            max_dim = VL_EMBEDDING_MAX_DIMENSION[self.model]
            if self.dimension > max_dim:
                raise ValueError(
                    f"dimension must be ≤ {max_dim} for model {self.model!r}, "
                    f"got {self.dimension}"
                )
        return self


class VLEmbeddingResult(OctenBaseModel):
    """A single VL embedding result.

    Attributes:
        index: Position in the input array. In fusion mode this is always 0.
        embedding: The generated vector.
        type: ``"fusion"`` when ``enable_fusion=True``; ``"vl"`` otherwise.
    """

    index: int = Field(..., description="Position in input array")
    embedding: List[float] = Field(..., description="Vector")
    type: Literal["vl", "fusion"] = Field(..., description="Result type")

    @property
    def dimension(self) -> int:
        """Vector dimension."""
        return len(self.embedding)


class VLEmbeddingUsage(OctenBaseModel):
    """Usage information for a VL embedding request.

    Attributes:
        input_tokens: Total input tokens.
        text_tokens: Tokens consumed by text inputs.
        image_tokens: Tokens consumed by image and (sampled) video frames.
        image_count: Number of images (excluding video-frame counts).
        duration: Total video duration in seconds.
    """

    input_tokens: Optional[int] = Field(None, ge=0, description="Total input tokens")
    text_tokens: Optional[int] = Field(None, ge=0, description="Text tokens")
    image_tokens: Optional[int] = Field(None, ge=0, description="Image/video tokens")
    image_count: Optional[int] = Field(None, ge=0, description="Number of images")
    duration: Optional[int] = Field(None, ge=0, description="Total video duration (seconds)")


class VLEmbeddingResponse(OctenBaseModel):
    """VL Embedding API response model.

    Raises ``OctenAPIError`` (via :attr:`items` / :attr:`results` /
    :attr:`usage`) when the server payload diverges from the documented
    schema; the raw ``data`` / ``meta`` dicts remain accessible as the
    escape hatch.

    A ``model_validator`` raises ``OctenAPIError`` when ``code != 0`` so
    200-with-error-code responses cannot slip through as silent successes.

    Attributes:
        code: Response code (0 = success).
        msg: Response message.
        request_id: Server-assigned request id.
        data: Response payload (``results`` and ``model``).
        meta: Metadata (``usage``, ``warning``).
    """

    code: int = Field(..., description="Response code")
    msg: str = Field(..., description="Response message")
    request_id: Optional[str] = Field(None, description="Request id")
    data: Dict[str, Any] = Field(..., description="Response data")
    meta: Dict[str, Any] = Field(..., description="Metadata")

    @model_validator(mode="after")
    def fail_on_non_zero_code(self) -> "VLEmbeddingResponse":
        """Raise OctenAPIError when the server returned a 200 with code != 0."""
        if self.code != 0:
            raise OctenAPIError(
                f"VL embedding returned non-zero code: {self.msg}",
                status_code=200,
                response_data={"data": self.data, "meta": self.meta},
                request_id=self.request_id,
            )
        return self

    @property
    def results(self) -> List[Dict[str, Any]]:
        """Raw result dicts. Use :attr:`items` for parsed models.

        Returns ``[]`` only when ``data.results`` is missing or explicitly empty;
        raises ``OctenAPIError`` when present-but-non-list (contract drift).
        """
        if "results" not in self.data:
            return []
        raw = self.data["results"]
        if not isinstance(raw, list):
            raise OctenAPIError(
                f"data.results is {type(raw).__name__}, expected list. "
                f"Inspect .data for the raw payload.",
                request_id=self.request_id,
            )
        return raw

    @property
    def items(self) -> List[VLEmbeddingResult]:
        """Per-result objects parsed into :class:`VLEmbeddingResult`.

        Raises:
            OctenAPIError: when any row in ``data.results`` is not a dict
                or fails to parse as a ``VLEmbeddingResult`` (likely a server
                contract drift). ``self.results`` remains accessible as the
                raw-dict escape hatch so callers can recover the surviving payload.
        """
        parsed: List[VLEmbeddingResult] = []
        for i, r in enumerate(self.results):
            if not isinstance(r, dict):
                raise OctenAPIError(
                    f"results[{i}] is {type(r).__name__}, expected object. "
                    f"Inspect .results for the raw payload.",
                    request_id=self.request_id,
                )
            try:
                parsed.append(VLEmbeddingResult(**r))
            except Exception as e:
                raise OctenAPIError(
                    f"results[{i}] malformed: {e}. "
                    f"Inspect .results for the raw payload.",
                    request_id=self.request_id,
                ) from e
        return parsed

    @property
    def model(self) -> Optional[str]:
        """Server-reported model used for this request."""
        v = self.data.get("model")
        return v if isinstance(v, str) else None

    @property
    def usage(self) -> Optional[VLEmbeddingUsage]:
        """Parsed usage breakdown, or None when absent.

        Raises:
            OctenAPIError: when ``meta.usage`` is present but fails to parse
                (likely a server contract drift).
        """
        raw = self.meta.get("usage")
        if raw is None:
            return None
        if not isinstance(raw, dict):
            raise OctenAPIError(
                f"meta.usage is {type(raw).__name__}, expected object. "
                f"Inspect .meta for the raw payload.",
                request_id=self.request_id,
            )
        try:
            return VLEmbeddingUsage(**raw)
        except Exception as e:
            raise OctenAPIError(
                f"meta.usage malformed: {e}. "
                f"Inspect .meta for the raw payload.",
                request_id=self.request_id,
            ) from e

    @property
    def warning(self) -> Optional[str]:
        """Non-fatal warning attached by the server (string only)."""
        v = self.meta.get("warning")
        return v if isinstance(v, str) else None

    def get_embeddings(self) -> List[List[float]]:
        """All embedding vectors in result order.

        Backed by :attr:`items` so contract drift surfaces as ``OctenAPIError``
        rather than silently misaligned indices.
        """
        return [it.embedding for it in self.items]

    def get_first_embedding(self) -> Optional[List[float]]:
        """First embedding vector (useful for fusion mode or single-input calls).

        Returns ``None`` only when the result list is empty.
        """
        vectors = self.get_embeddings()
        return vectors[0] if vectors else None
