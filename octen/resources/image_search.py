"""Image Search API resource wrapper (invite-only beta)"""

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

    If ``inputs`` is supplied it is used verbatim. Otherwise the array is
    assembled from ``query`` (text) and ``image_url`` (public image URL).

    Raises:
        OctenValidationError: when none of ``inputs``/``query``/``image_url``
            is provided.
    """
    if inputs is not None:
        return inputs

    built: List[dict] = []
    if query is not None:
        built.append({"type": "text", "data": query})
    if image_url is not None:
        built.append({"type": "image", "url": image_url})

    if not built:
        raise OctenValidationError(
            "At least one of `query`, `image_url`, or `inputs` is required."
        )
    return built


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
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        safesearch: Optional[str] = None,
        html_snippet: Optional[HtmlSnippetOptions] = None,
        timeout: Optional[float] = None,
    ) -> ImageSearchResponse:
        """In Beta. Contact us to request beta access.

        Execute an image search. Pass ``topic="design"`` for UI design
        references — each result then carries a structured style ``summary``
        and an ``html_snippet`` for building/restyling frontends.

        Args:
            query: Text query (builds a ``{"type": "text", "data": query}`` input).
            image_url: Public image URL (builds a ``{"type": "image", "url": ...}``
                input). At least one of ``query``/``image_url``/``inputs`` required.
            inputs: Advanced override; when provided it is sent verbatim and
                ``query``/``image_url`` are ignored.
            topic: Search category (general/design, default general).
            count: Number of results (1-10, default 5).
            include_domains: List of included domains.
            exclude_domains: List of excluded domains.
            time_range: Relative time window (day/week/month/year or d/w/m/y).
            start_time: Start time (ISO 8601 format).
            end_time: End time (ISO 8601 format).
            safesearch: Safesearch level (off/strict, default strict).
            html_snippet: HTML snippet options.
            timeout: Request timeout (seconds), overrides default.

        Returns:
            ImageSearchResponse: Image search response object.

        Raises:
            OctenValidationError: parameter validation failed (e.g. no input).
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

        request = ImageSearchRequest(
            inputs=built_inputs,
            topic=topic,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            safesearch=safesearch,
            html_snippet=html_snippet,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_IMAGE_SEARCH,
            json=request.model_dump(exclude_none=True),
            timeout=timeout,
        )

        return ImageSearchResponse(**response_data)
