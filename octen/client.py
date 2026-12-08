"""Octen API synchronous client"""

import os
from typing import Optional
from .core.http_client import HTTPClient
from .resources.search import SearchResource
from .resources.embedding import EmbeddingResource
from .resources.vl_embedding import VLEmbeddingResource
from .resources.chat import ChatResource
from .resources.extract import ExtractResource
from .resources.place_search import PlaceSearchResource
from .resources.design_search import DesignSearchResource
from .resources.image_search import ImageSearchResource
from .resources.video_search import VideoSearchResource
from .resources.monitors import MonitorsResource
from .resources.search_agent import SearchAgentResource
from .utils.constants import (
    DEFAULT_BASE_URL,
    DEFAULT_CHAT_TIMEOUT,
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT,
)


class Octen:
    """Octen API synchronous client

    Provides convenient access to the Octen API with search, embedding,
    chat, and extract capabilities.

    Attributes:
        search: Search API resource
        embedding: Embedding API resource
        vl_embedding: VL (multimodal) Embedding API resource
        chat: Chat API resource
        extract: Extract API resource
        place_search: Place Search API resource
        image_search: Image Search API resource
        video_search: Video Search API resource (invite-only beta)
        design_search: Design Search API resource

    Example:
        Basic usage::

            from octen import Octen

            # Using context manager (recommended)
            with Octen(api_key="your-api-key") as client:
                # Search
                response = client.search.search("Python programming", count=5)
                for result in response.results:
                    print(result['title'])

                # Create embedding
                embedding = client.embedding.create("Hello, world!")
                vector = embedding.get_first_embedding()

        Custom configuration::

            with Octen(
                api_key="your-api-key",
                base_url="https://api.octen.ai",
                timeout=60.0,
                max_retries=5
            ) as client:
                # Using custom timeout
                response = client.search.search(
                    "complex query",
                    timeout=120.0
                )

        Without context manager::

            client = Octen(api_key="your-api-key")
            try:
                response = client.search.search("query")
            finally:
                client.close()  # Ensure connection closed
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: Optional[float] = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http2: bool = True,
        *,
        retry_after_send: bool = True,
    ):
        """Initialize Octen client

        Args:
            api_key: Octen API key. If not provided, reads from the
                ``OCTEN_API_KEY`` environment variable.
            base_url: API base URL (default: https://api.octen.ai)
            timeout: Default request timeout in seconds. Left unset, each
                endpoint keeps its own default (30s, and 60s for chat). Set
                explicitly, it applies to every endpoint including chat; a
                per-call ``timeout`` still overrides it.
            max_retries: Maximum number of retries (default: 3)
            http2: Whether to enable HTTP/2 (default: True)
            retry_after_send: Keyword-only. Whether failures after the request
                may have been sent are retried (default: True). Set False to
                raise a client-side timeout or a connection dropped
                mid-response at once: such a call may already have been served
                and billed. Failures known not to be sent and 408/429/5xx
                responses are retried either way.

        Raises:
            OctenAuthenticationError: if no api_key is provided and
                ``OCTEN_API_KEY`` is not set.
        """
        # Distinguish "explicitly empty" from "not provided": only fall back
        # to the env var when api_key is None. Passing api_key="" must NOT
        # silently authenticate via a shell-set OCTEN_API_KEY (e.g. when a
        # caller reads the key from a config file that returned an empty
        # value).
        if api_key is None:
            api_key = os.environ.get("OCTEN_API_KEY")
        if not api_key:
            from .core.exceptions import OctenAuthenticationError
            raise OctenAuthenticationError(
                "No API key provided. Pass a non-empty api_key or set the "
                "OCTEN_API_KEY environment variable."
            )

        # An unset timeout leaves each endpoint its own default; an explicit
        # one applies everywhere, chat included — it used to be overridden by
        # the chat default, so a caller asking for 0.15s silently got 60s.
        http_timeout = DEFAULT_TIMEOUT if timeout is None else timeout
        chat_timeout = DEFAULT_CHAT_TIMEOUT if timeout is None else timeout

        # Create HTTP client (core request layer)
        self._http_client = HTTPClient(
            base_url=base_url,
            api_key=api_key,
            timeout=http_timeout,
            max_retries=max_retries,
            http2=http2,
            retry_after_send=retry_after_send,
        )

        # Initialize resources (business layer)
        self.search = SearchResource(self._http_client)
        self.embedding = EmbeddingResource(self._http_client)
        self.vl_embedding = VLEmbeddingResource(self._http_client)
        self.chat = ChatResource(self._http_client, default_timeout=chat_timeout)
        self.extract = ExtractResource(self._http_client)
        self.place_search = PlaceSearchResource(self._http_client)
        self.image_search = ImageSearchResource(self._http_client)
        self.video_search = VideoSearchResource(self._http_client)
        self.design_search = DesignSearchResource(self._http_client)
        self.monitors = MonitorsResource(self._http_client)
        self.search_agent = SearchAgentResource(self._http_client)

    def close(self):
        """Close client and release connection pool resources

        Should be called manually when not using context manager.
        """
        self._http_client.close()

    def __enter__(self):
        """Support context manager protocol"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Automatically close client when exiting context manager"""
        self.close()
        return False

    def __repr__(self) -> str:
        """Return string representation of client"""
        return f"Octen(base_url={self._http_client.base_url!r})"
