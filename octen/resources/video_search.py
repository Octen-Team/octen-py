"""Video Search API resource wrapper (invite-only beta)"""

from typing import Optional
from ..core.json_body import json_body
from .base import Resource
from ..models.video_search import VideoSearchRequest, VideoSearchResponse
from ..utils.constants import ENDPOINT_VIDEO_SEARCH


class VideoSearchResource(Resource):
    """Video Search API resource.

    Provides text-driven video search.
    """

    def search(
        self,
        query: str,
        count: Optional[int] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        safesearch: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> VideoSearchResponse:
        """In Beta. Contact us to request beta access.

        Execute a video search.

        Args:
            query: Text query (required; builds a single text input).
            count: Number of results (1-10, default 5).
            time_range: Relative time window (day/week/month/year or d/w/m/y).
            start_time: Start time (ISO 8601 format).
            end_time: End time (ISO 8601 format).
            safesearch: Safesearch level (off/strict, default strict).
            timeout: Request timeout (seconds), overrides default.

        Returns:
            VideoSearchResponse: Video search response object.

        Raises:
            OctenValidationError: parameter validation failed.
            OctenAPIError: API request failed.
            OctenTimeoutError: request timeout.

        Example:
            >>> from octen import Octen
            >>> client = Octen(api_key="your-api-key")
            >>> response = client.video_search.search(query="how to make pasta")
            >>> for result in response.results:
            ...     print(result["title"], result["url"])
        """
        request = self._build_request(
            VideoSearchRequest,
            "video search",
            inputs=[{"type": "text", "data": query}],
            count=count,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            safesearch=safesearch,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_VIDEO_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            VideoSearchResponse, "video search", response_data
        )
