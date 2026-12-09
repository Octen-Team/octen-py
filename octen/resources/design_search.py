"""Design Search API resource wrapper"""

from typing import Any, Dict, Optional, Union

from ..core.json_body import json_body
from ..models.design_search import (
    DesignImageOptions,
    DesignSearchRequest,
    DesignSearchResponse,
    DesignWebSearchOptions,
)
from ..utils.constants import ENDPOINT_DESIGN_SEARCH
from .base import Resource


class DesignSearchResource(Resource):
    """Design Search API resource

    Finds design references -- screenshots of web pages, page sections, app
    screens and slides, with their design values -- plus web results on the
    same query.
    """

    def search(
        self,
        query: Optional[str] = None,
        images: Optional[Union[DesignImageOptions, Dict[str, Any]]] = None,
        web_search: Optional[Union[DesignWebSearchOptions, Dict[str, Any]]] = None,
        timeout: Optional[float] = None,
    ) -> DesignSearchResponse:
        """Find design references.

        Each image result carries its ``type`` (``web_page``, ``web_section``,
        ``app_screen`` or ``slide``), the image and thumbnail URLs, its
        ``design_facts`` (colors, fonts, font sizes...) and, where it has
        reusable code, a ``snippet``. Images that belong to one page or deck
        carry a ``group``; pass its ``group_id`` as ``images.group_id`` to get
        the whole group, in which case ``query`` may be omitted.

        Args:
            query: What to find design references for. Required unless
                ``images.group_id`` is set.
            images: Image result options (count, design_facts, snippet,
                group_id), as a model or a dict
            web_search: Web result options, as a model or a dict; they do not
                affect the images
            timeout: Request timeout in seconds

        Returns:
            DesignSearchResponse: ``images`` plus web ``results``

        Raises:
            OctenValidationError: Parameter validation failed
            OctenAPIError: API request failed
            OctenTimeoutError: Request timeout

        Example:
            >>> r = client.design_search.search(
            ...     "pricing page with three tiers",
            ...     images=DesignImageOptions(count=5),
            ... )
            >>> for image in r.images:
            ...     print(image["type"], image["url"])
        """
        request = self._build_request(
            DesignSearchRequest,
            "design_search",
            query=query,
            images=images,
            web_search=web_search,
        )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_DESIGN_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(DesignSearchResponse, "design_search", response_data)
