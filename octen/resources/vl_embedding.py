"""VL (Vision-Language) Embedding API resource wrapper"""

from typing import Union, List, Optional, Dict, Any
from pydantic import ValidationError
from ..core.json_body import json_body
from .base import Resource
from ..core.exceptions import OctenValidationError
from ..models.vl_embedding import (
    VLEmbeddingContent,
    VLEmbeddingInput,
    VLEmbeddingRequest,
    VLEmbeddingResponse,
)
from ..utils.constants import ENDPOINT_VL_EMBEDDING


ContentLike = Union[VLEmbeddingContent, Dict[str, Any]]


def _build_vl_request(
    model: str,
    contents: List[ContentLike],
    enable_fusion: Optional[bool],
    dimension: Optional[int],
    fps: Optional[float],
    instruct: Optional[str],
) -> VLEmbeddingRequest:
    """Construct a VLEmbeddingRequest, converting Pydantic errors into OctenValidationError.

    Lets callers pass the natural dict form (``[{"text": "..."}, {"image": "..."}]``)
    without losing the validator on :class:`VLEmbeddingContent`. Both the
    typo-guard (``OctenRequestModel.extra="forbid"``) and the exactly-one
    modality check still run when a dict is supplied.

    All exception paths surface as :class:`OctenValidationError` so callers
    can write a single ``except OctenValidationError`` block regardless of
    which kind of mistake they made.
    """
    normalised: List[VLEmbeddingContent] = []
    for i, c in enumerate(contents):
        if isinstance(c, VLEmbeddingContent):
            normalised.append(c)
        elif isinstance(c, dict):
            try:
                normalised.append(VLEmbeddingContent(**c))
            except ValidationError as e:
                raise OctenValidationError(
                    f"contents[{i}] failed validation: {e}",
                    errors=e.errors(),
                ) from e
        else:
            raise OctenValidationError(
                f"contents[{i}] must be VLEmbeddingContent or dict, "
                f"got {type(c).__name__}"
            )

    try:
        return VLEmbeddingRequest(
            model=model,
            input=VLEmbeddingInput(contents=normalised),
            enable_fusion=enable_fusion,
            dimension=dimension,
            fps=fps,
            instruct=instruct,
        )
    except ValidationError as e:
        raise OctenValidationError(
            f"VL embedding request failed validation: {e}",
            errors=e.errors(),
        ) from e


class VLEmbeddingResource(Resource):
    """VL Embedding API resource.

    Converts multimodal input (text, images, videos) into vector
    representations. Two output modes (selected by ``enable_fusion``):

    - **Fusion** (``enable_fusion=True``) — all contents collapse into a
      single fused vector (``type="fusion"``).
    - **Independent** (``enable_fusion`` omitted or ``False``) — one
      vector per content element (``type="vl"``). This is the server
      default when ``enable_fusion`` is omitted.

    Example::

        from octen import Octen

        with Octen(api_key="your-api-key") as client:
            # Text + image fused into one vector
            response = client.vl_embedding.create(
                model="octen-vl-embedding-large",
                contents=[
                    {"text": "Outdoor tent, 3-4 person, waterproof"},
                    {"image": "https://example.com/tent.jpg"},
                ],
                enable_fusion=True,
                dimension=2048,
            )
            vector = response.get_first_embedding()
    """

    def create(
        self,
        model: str,
        contents: List[ContentLike],
        enable_fusion: Optional[bool] = None,
        dimension: Optional[int] = None,
        fps: Optional[float] = None,
        instruct: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> VLEmbeddingResponse:
        """Create a multimodal embedding.

        Args:
            model: Embedding model — ``"octen-vl-embedding"`` or
                ``"octen-vl-embedding-large"``.
            contents: List of content elements. Each item is either a
                ``VLEmbeddingContent`` or a dict with exactly one of
                ``text`` / ``image`` / ``video``. Max 20 total, 5 images, 1 video.
            enable_fusion: When True, return a single fused vector across all
                contents; when False, return one vector per element. Omit
                (default) to inherit the server default (``False``). Note that
                ``enable_fusion=False`` and omitting the field produce different
                wire payloads — the SDK uses ``exclude_none=True``.
            dimension: Output dimensionality. Capped by the model's max
                (2048 for ``octen-vl-embedding``, 4096 for ``octen-vl-embedding-large``).
                Omit to inherit the model's max.
            fps: Video frame sampling density (0 ≤ x ≤ 1). Omit to inherit the
                server default (``1``); smaller values reduce frames and lower
                video token usage.
            instruct: Custom task description guiding the encoder. Omit to
                inherit the server default (``"Represent the user's input."``).
            timeout: HTTP request timeout in seconds, overrides the client default.

        Returns:
            VLEmbeddingResponse: parsed response.

        Raises:
            OctenValidationError: parameter validation failed (unknown model,
                exactly-one-modality violation, count/dimension limits, or any
                ``contents`` item that is neither dict nor VLEmbeddingContent).
            OctenAPIError: API request failed, or the response payload diverged
                from the documented schema.
            OctenTimeoutError: request timeout.

        Example:
            >>> # Text-only
            >>> response = client.vl_embedding.create(
            ...     model="octen-vl-embedding",
            ...     contents=[{"text": "What is multimodal vector search?"}],
            ... )
            >>>
            >>> # Independent image embeddings
            >>> response = client.vl_embedding.create(
            ...     model="octen-vl-embedding",
            ...     contents=[
            ...         {"image": "https://example.com/p1.jpg"},
            ...         {"image": "https://example.com/p2.jpg"},
            ...     ],
            ...     enable_fusion=False,
            ... )
            >>> for item in response.items:
            ...     print(item.index, item.dimension, item.type)
        """
        request = _build_vl_request(model, contents, enable_fusion, dimension, fps, instruct)

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_VL_EMBEDDING,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            VLEmbeddingResponse, "VL embedding", response_data
        )
