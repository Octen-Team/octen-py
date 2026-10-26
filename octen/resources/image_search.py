"""Image Search API resource wrapper"""

from typing import Optional, List
from .base import Resource
from ..core.exceptions import OctenValidationError
from ..models.image_search import (
    ImageSearchRequest,
    ImageSearchResponse,
    HtmlSnippetOptions,
)
from ..utils.constants import ENDPOINT_IMAGE_SEARCH


def _build_image_inputs(
    query: Optional[str],
    image_url: Optional[str],
    inputs: Optional[List[dict]],
) -> List[dict]:
    """Build the ``inputs`` array for an image-search request.

    The endpoint takes exactly one input, so ``query`` and ``image_url`` are
    alternatives, not a pair. Passing both used to build a two-element array
    that the API always rejected with 400 "Inputs exceeds 1 entries".

    If ``inputs`` is supplied it is used verbatim.

    Raises:
        OctenValidationError: when neither or both of ``query``/``image_url``
            are provided.
    """
    if inputs is not None:
        return inputs

    if query is not None and image_url is not None:
        raise OctenValidationError(
            "Pass either `query` or `image_url`, not both: image search accepts "
            "exactly one input (one text input or one image input)."
        )
    if query is not None:
        return [{"type": "text", "data": query}]
    if image_url is not None:
        return [{"type": "image", "url": image_url}]

    raise OctenValidationError(
        "One of `query`, `image_url`, or `inputs` is required."
    )


class ImageSearchResource(Resource):
    """Image Search API resource.

    Provides multimodal image search (text query and/or a reference image URL).
    """

    def search(
        self,
        query: Optional[str] = None,
        image_url: Optional[str] = None,
        inputs: Optional[List[dict]] = None,
        topic: Optional[str] = None,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        safesearch: Optional[str] = None,
        html_snippet: Optional[HtmlSnippetOptions] = None,
        timeout: Optional[float] = None,
    ) -> ImageSearchResponse:
        """Execute an image search.

        .. deprecated::
            ``topic`` and ``html_snippet`` serve the design corpus, which is
            withdrawn from the public surface pending an endpoint of its own.
            They are still accepted so upgrading does not break callers, but
            do not reach for them in new code.

        Pass ``topic="design"`` for UI design
        references — each result then carries a structured style ``summary``
        and an ``html_snippet`` for building/restyling frontends.

        Args:
            query: Text query (builds a ``{"type": "text", "data": query}`` input).
            image_url: Public image URL (builds a ``{"type": "image", "url": ...}``
                input). Exactly one of ``query``/``image_url``/``inputs``.
            inputs: Advanced override; when provided it is sent verbatim and
                ``query``/``image_url`` are ignored.
            topic: Deprecated. Search category (general/design).
            count: Number of results (1-10, default 5).
            include_domains: List of included domains.
            exclude_domains: List of excluded domains.
            safesearch: Safesearch level (off/strict, default strict).
            html_snippet: Deprecated. HTML snippet options; only populated
                for ``topic="design"``.
            timeout: Request timeout (seconds), overrides default.

        Returns:
            ImageSearchResponse: Image search response object.

        Raises:
            OctenValidationError: parameter validation failed (no input, or
                both ``query`` and ``image_url`` given).
            OctenAPIError: API request failed.
            OctenTimeoutError: request timeout.

        Example:
            >>> from octen import Octen
            >>> client = Octen(api_key="your-api-key")
            >>> response = client.image_search.search(query="golden retriever")
            >>> for result in response.results:
            ...     print(result["title"], result["url"])
        """
        built_inputs = _build_image_inputs(query, image_url, inputs)

        request = self._build_request(
            ImageSearchRequest,
            "image search",
            inputs=built_inputs,
            topic=topic,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            safesearch=safesearch,
            html_snippet=html_snippet,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_IMAGE_SEARCH,
            json=request.model_dump(exclude_none=True, mode="json"),
            timeout=timeout,
        )

        return self._parse_response(
            ImageSearchResponse, "image search", response_data
        )
