"""Octen API asynchronous client"""

import os
from typing import Optional, List, Dict, Any, Type, TypeVar, Union, cast

from .core.json_body import json_body
from .core.async_http_client import AsyncHTTPClient
from .core.streaming import AsyncStream
from .resources.search import SearchResource
from .resources.embedding import EmbeddingResource
from .resources.base import Resource
from .resources.vl_embedding import ContentLike, _build_vl_request
from .resources.extract import ExtractResource
from .resources.place_search import PlaceSearchResource
from .resources.design_search import DesignSearchResource
from .resources.image_search import ImageSearchResource, _build_image_inputs
from .resources.video_search import VideoSearchResource
from .resources.monitors import MonitorsResource, _Call as _MonitorCall
from .resources.search_agent import SearchAgentResource
from .models.search_agent import SearchAgentResponse, SearchAgentTask
from ._not_given import NOT_GIVEN
from .models.monitor import (
    MonitorDeleteResponse,
    MonitorEventListResponse,
    MonitorListResponse,
    MonitorResponse,
    MonitorRunListResponse,
    MonitorRunResponse,
    MonitorTriggerResponse,
)
from .models.extract import ExtractBrandOptions, ExtractHTMLOptions, ExtractLinksOptions
from .models.design_search import DesignImageOptions, DesignWebSearchOptions
from .models.search import (
    FullContentOptions,
    HighlightOptions,
    SubjectsOptions,
    EntitiesOptions,
    BusinessRecordOptions,
    NewsSearchResponse,
    PulseSearchResponse,
    BusinessSearchResponse,
)
from .models.place_search import (
    UserLocation,
    PlacesOptions,
    PlaceWebSearchOptions,
    PlaceSearchResponse,
)
from .models.chat import (
    ChatMessage,
    ResponseFormat,
    Tool,
    OctenSearchTool,
    OctenBroadSearchTool,
    Reasoning,
    ChatRequest,
    ChatCompletion,
)
from .resources.chat import _normalise_tool
from .utils.constants import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    DEFAULT_MAX_RETRIES,
    ENDPOINT_CHAT,
    DEFAULT_CHAT_TIMEOUT,
)


class AsyncChatResource(Resource):
    """Async Chat API resource.

    Mirrors :class:`~octen.resources.chat.ChatResource` but for use
    with ``async``/``await``. Inherits ``Resource`` for the shared validation
    and response-parsing boundary — the exception families must not depend on
    which client you picked.
    """

    def __init__(self, client: AsyncHTTPClient, default_timeout: Optional[float] = None):
        super().__init__(client)
        self._default_timeout = (
            DEFAULT_CHAT_TIMEOUT if default_timeout is None else default_timeout
        )

    async def create(
        self,
        messages: List[Union[ChatMessage, Dict[str, Any]]],
        model: str,
        stream: bool = False,
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        min_p: Optional[float] = None,
        top_a: Optional[float] = None,
        repetition_penalty: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
        presence_penalty: Optional[float] = None,
        response_format: Optional[ResponseFormat] = None,
        stop: Optional[List[str]] = None,
        seed: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        reasoning_max_tokens: Optional[int] = None,
        verbosity: Optional[str] = None,
        parallel_tool_calls: Optional[bool] = None,
        previous_response_id: Optional[str] = None,
        logprobs: Optional[bool] = None,
        top_logprobs: Optional[int] = None,
        logit_bias: Optional[Dict[str, float]] = None,
        tools: Optional[
            List[Union[Tool, OctenSearchTool, OctenBroadSearchTool, Dict[str, Any]]]
        ] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        user: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> Union[ChatCompletion, AsyncStream]:
        """Create a chat completion asynchronously.

        Parameters are identical to the synchronous
        :meth:`~octen.resources.chat.ChatResource.create`. Web search is enabled
        by passing an :class:`~octen.models.chat.OctenSearchTool` (or an
        :class:`~octen.models.chat.OctenBroadSearchTool` for broad multi-query
        search) in ``tools``.

        Returns:
            :class:`~octen.models.chat.ChatCompletion` when ``stream=False``,
            or an :class:`~octen.core.streaming.AsyncStream` when ``stream=True``.
        """
        # Normalise messages
        normalised_messages = []
        for msg in messages:
            if isinstance(msg, dict):
                normalised_messages.append(ChatMessage(**msg))
            else:
                normalised_messages.append(msg)

        # Normalise tools (function tools and the octen_search /
        # octen_broad_search server tools)
        # `is not None`, not truthiness: an explicit `tools=[]` says "no tools
        # for this turn", which is different from omitting the field.
        normalised_tools = None
        if tools is not None:
            normalised_tools = [_normalise_tool(tool) for tool in tools]

        # Build reasoning config only when an effort or budget is supplied
        reasoning = None
        if reasoning_effort is not None or reasoning_max_tokens is not None:
            reasoning = Reasoning(effort=reasoning_effort, max_tokens=reasoning_max_tokens)

        request = self._build_request(
            ChatRequest,
            "chat",
            model=model,
            messages=normalised_messages,
            stream=stream if stream else None,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            min_p=min_p,
            top_a=top_a,
            repetition_penalty=repetition_penalty,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
            response_format=response_format,
            stop=stop,
            seed=seed,
            reasoning=reasoning,
            verbosity=verbosity,
            parallel_tool_calls=parallel_tool_calls,
            previous_response_id=previous_response_id,
            logprobs=logprobs,
            top_logprobs=top_logprobs,
            logit_bias=logit_bias,
            tools=normalised_tools,
            tool_choice=tool_choice,
            user=user,
        )

        payload = json_body(request, exclude_none=True)

        effective_timeout = timeout if timeout is not None else self._default_timeout

        if stream:
            return self._client.stream_request(
                method="POST",
                endpoint=ENDPOINT_CHAT,
                json=payload,
                timeout=effective_timeout,
            )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_CHAT,
            json=payload,
            timeout=effective_timeout,
        )
        return self._parse_response(ChatCompletion, "chat", response_data)



class AsyncSearchResource(SearchResource):
    """Async Search API resource

    Inherits from synchronous SearchResource but uses async HTTP client
    """

    async def search(
        self,
        query: str,
        *,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        include_text: Optional[List[str]] = None,
        exclude_text: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        format: Optional[str] = None,
        safesearch: Optional[str] = None,
        full_content: Optional[FullContentOptions] = None,
        include_images: Optional[bool] = None,
        timeout: Optional[float] = None,
        result_type: Optional[str] = None,
        user_location: Optional[UserLocation] = None,
    ):
        """Execute web search asynchronously.

        Signature copied parameter for parameter from
        :meth:`~octen.resources.search.SearchResource.search`, so a positional
        call binds the same way and a bad call shape raises the same TypeError.
        The previous ``*args, **kwargs`` form ignored positional arguments
        entirely — ``search("q")`` sent no query at all.
        """
        from octen.models.search import SearchRequest, SearchResponse
        from octen.utils.constants import ENDPOINT_SEARCH

        request = self._build_request(
            SearchRequest,
            "search",
            query=query,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            include_text=include_text,
            exclude_text=exclude_text,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            format=format,
            safesearch=safesearch,
            full_content=full_content,
            include_images=include_images,
            result_type=result_type,
            user_location=user_location,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(SearchResponse, "search", response_data)

    async def search_premier(
        self,
        query: str,
        result_type: Optional[str] = None,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        include_text: Optional[List[str]] = None,
        exclude_text: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        format: Optional[str] = None,
        safesearch: Optional[str] = None,
        full_content: Optional[FullContentOptions] = None,
        include_images: Optional[bool] = None,
        timeout: Optional[float] = None,
        *,
        user_location: Optional[UserLocation] = None,
    ):
        """Web Search Premier, asynchronously.

        Signature copied parameter for parameter from
        :meth:`~octen.resources.search.SearchResource.search_premier`.
        """
        from octen.models.search import PremierSearchRequest, SearchResponse
        from octen.utils.constants import ENDPOINT_SEARCH_PREMIER

        request = self._build_request(
            PremierSearchRequest,
            "search_premier",
            query=query,
            result_type=result_type,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            include_text=include_text,
            exclude_text=exclude_text,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            format=format,
            safesearch=safesearch,
            full_content=full_content,
            include_images=include_images,
            user_location=user_location,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_SEARCH_PREMIER,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(SearchResponse, "search_premier", response_data)

    async def news_search(
        self,
        query: str,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        full_content: Optional[FullContentOptions] = None,
        subjects: Optional[SubjectsOptions] = None,
        timeout: Optional[float] = None,
    ) -> NewsSearchResponse:
        """Search recent news (async).

        Returns ranked articles and ``subjects`` -- the coverage grouped into
        storylines with summaries; see the sync method for the full parameter notes.
        """
        from octen.utils.constants import ENDPOINT_NEWS_SEARCH
        from octen.models.search import NewsSearchRequest, NewsSearchResponse

        request = self._build_request(
            NewsSearchRequest,
            "news_search",
            query=query,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            full_content=full_content,
            subjects=subjects,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_NEWS_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(NewsSearchResponse, "news_search", response_data)

    async def business_search(
        self,
        query: str,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        full_content: Optional[FullContentOptions] = None,
        entities: Optional[EntitiesOptions] = None,
        timeout: Optional[float] = None,
        *,
        records: Optional[BusinessRecordOptions] = None,
    ) -> BusinessSearchResponse:
        """Look up a company or a person (async).

        Returns entity cards alongside the ranked sources. The domain, time
        and language filters narrow the results only, never the cards; see the
        sync method for the full parameter notes.
        """
        from octen.utils.constants import ENDPOINT_BUSINESS_SEARCH
        from octen.models.search import (
            BusinessSearchRequest,
            BusinessSearchResponse,
        )

        request = self._build_request(
            BusinessSearchRequest,
            "business_search",
            query=query,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            full_content=full_content,
            entities=entities,
            records=records,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_BUSINESS_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            BusinessSearchResponse, "business_search", response_data
        )

    async def pulse_search(
        self,
        query: str,
        mode: Optional[str] = None,
        count: Optional[int] = None,
        safesearch: Optional[str] = None,
        include_images: Optional[bool] = None,
        highlight: Optional[HighlightOptions] = None,
        full_content: Optional[FullContentOptions] = None,
        timeout: Optional[float] = None,
    ) -> PulseSearchResponse:
        """Predict the URL a query most likely means (async).

        Parameters identical to the synchronous
        :meth:`~octen.resources.search.SearchResource.pulse_search`.
        """
        from octen.utils.constants import ENDPOINT_PULSE_SEARCH
        from octen.models.search import PulseSearchRequest

        request = self._build_request(
            PulseSearchRequest,
            "pulse_search",
            query=query,
            mode=mode,
            count=count,
            safesearch=safesearch,
            include_images=include_images,
            highlight=highlight,
            full_content=full_content,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_PULSE_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(PulseSearchResponse, "pulse_search", response_data)

    async def simple_search(
        self,
        query: str,
        count: int = 5,
        timeout: Optional[float] = None,
    ):
        """Async simplified search interface"""
        return await self.search(query=query, count=count, timeout=timeout)

    async def broad_search(
        self,
        query: str,
        *,
        max_queries: Optional[int] = None,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        include_text: Optional[List[str]] = None,
        exclude_text: Optional[List[str]] = None,
        language: Optional[List[str]] = None,
        time_basis: Optional[str] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        highlight: Optional[HighlightOptions] = None,
        format: Optional[str] = None,
        safesearch: Optional[str] = None,
        full_content: Optional[FullContentOptions] = None,
        include_images: Optional[bool] = None,
        timeout: Optional[float] = None,
        result_type: Optional[str] = None,
        user_location: Optional[UserLocation] = None,
    ):
        """Execute a broad multi-angle web search asynchronously.

        Signature copied parameter for parameter from
        :meth:`~octen.resources.search.SearchResource.broad_search`.
        """
        from octen.models.search import (
            SearchOptions,
            BroadSearchRequest,
            BroadSearchResponse,
        )
        from octen.utils.constants import ENDPOINT_BROAD_SEARCH

        options = self._build_request(
            SearchOptions,
            "broad search",
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            include_text=include_text,
            exclude_text=exclude_text,
            language=language,
            time_basis=time_basis,
            time_range=time_range,
            start_time=start_time,
            end_time=end_time,
            highlight=highlight,
            format=format,
            safesearch=safesearch,
            full_content=full_content,
            include_images=include_images,
            result_type=result_type,
            user_location=user_location,
        )
        has_options = bool(options.model_dump(exclude_none=True))
        request = self._build_request(
            BroadSearchRequest,
            "broad search",
            query=query,
            max_queries=max_queries,
            search_options=options if has_options else None,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_BROAD_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            BroadSearchResponse, "broad search", response_data
        )


class AsyncEmbeddingResource(EmbeddingResource):
    """Async Embedding API resource

    Inherits from synchronous EmbeddingResource but uses async HTTP client
    """

    async def create(
        self,
        input: Union[str, List[str]],
        model: Optional[str] = None,
        dimension: Optional[int] = None,
        input_type: Optional[str] = None,
        *,
        timeout: Optional[float] = None,
    ):
        """Create text embeddings asynchronously.

        The signature is copied parameter for parameter from
        :meth:`~octen.resources.embedding.EmbeddingResource.create` so
        positional calls bind the same way and an unknown or duplicated
        argument raises the same TypeError. The previous ``**kwargs`` form
        cherry-picked known keys, so ``create("hello")`` sent no input at all
        and ``typo=1`` was dropped in silence.
        """
        from octen.models.embedding import EmbeddingRequest, EmbeddingResponse
        from octen.utils.constants import ENDPOINT_EMBEDDING

        request = self._build_request(
            EmbeddingRequest,
            "embedding",
            input=input,
            model=model,
            dimension=dimension,
            input_type=input_type,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_EMBEDDING,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(EmbeddingResponse, "embedding", response_data)

    async def embed_query(self, text: str, model: Optional[str] = None,
                         dimension: Optional[int] = None, timeout: Optional[float] = None):
        """Embed query text asynchronously"""
        response = await self.create(
            input=[text],
            model=model,
            dimension=dimension,
            input_type="query",
            timeout=timeout,
        )
        return response.get_first_embedding() or []

    async def embed_documents(self, texts, model: Optional[str] = None,
                             dimension: Optional[int] = None, timeout: Optional[float] = None):
        """Embed document text list asynchronously"""
        response = await self.create(
            input=texts,
            model=model,
            dimension=dimension,
            input_type="document",
            timeout=timeout,
        )
        return response.get_embeddings()


class AsyncVLEmbeddingResource(Resource):
    """Async VL Embedding API resource.

    Mirrors :class:`~octen.resources.vl_embedding.VLEmbeddingResource` but
    uses the async HTTP client. Does NOT inherit from the sync resource:
    Python method resolution would otherwise leave the sync ``create`` as
    a sibling method on the instance, and calling it accidentally would
    return an un-awaited coroutine. The signature is intentionally explicit
    (no ``*args`` / ``**kwargs``) so caller typos fail fast at the SDK boundary.
    """

    async def create(
        self,
        model: str,
        contents: List[ContentLike],
        enable_fusion: Optional[bool] = None,
        dimension: Optional[int] = None,
        fps: Optional[float] = None,
        instruct: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        """Create a multimodal embedding asynchronously.

        Parameters identical to the synchronous
        :meth:`~octen.resources.vl_embedding.VLEmbeddingResource.create`;
        requires ``await``.

        Raises:
            OctenValidationError: parameter validation failed (unknown model,
                exactly-one-modality violation, count/dimension limits, or any
                ``contents`` item that is neither dict nor VLEmbeddingContent).
            OctenAPIError: API request failed, or the response payload diverged
                from the documented schema.
            OctenTimeoutError: request timeout.
        """
        from octen.models.vl_embedding import VLEmbeddingResponse
        from octen.utils.constants import ENDPOINT_VL_EMBEDDING

        request = _build_vl_request(model, contents, enable_fusion, dimension, fps, instruct)

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_VL_EMBEDDING,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            VLEmbeddingResponse, "VL embedding", response_data
        )


class AsyncExtractResource(ExtractResource):
    """Async Extract API resource.

    Mirrors :class:`~octen.resources.extract.ExtractResource` but uses the
    async HTTP client. The signature is intentionally explicit (no
    ``*args`` / ``**kwargs``) so caller typos fail fast at the SDK boundary.
    """

    async def extract(
        self,
        urls: List[str],
        format: Optional[str] = None,
        max_age_seconds: Optional[int] = None,
        query: Optional[str] = None,
        timeout: Optional[int] = None,
        include_images: Optional[bool] = None,
        include_videos: Optional[bool] = None,
        include_audio: Optional[bool] = None,
        request_timeout: Optional[float] = None,
        mode: Optional[str] = None,
        include_links: Optional[Union[ExtractLinksOptions, Dict[str, Any]]] = None,
        include_html: Optional[Union[ExtractHTMLOptions, Dict[str, Any]]] = None,
        include_brand: Optional[Union[ExtractBrandOptions, Dict[str, Any]]] = None,
    ):
        """Extract structured content from URLs asynchronously.

        Parameters identical to the synchronous
        :meth:`~octen.resources.extract.ExtractResource.extract`; requires ``await``.
        That docstring carries the ``mode`` guidance. With ``mode="advanced"``
        or ``"auto"``, raise ``timeout`` (e.g. 60) and ``request_timeout``
        accordingly (e.g. 90).

        Raises:
            OctenValidationError: parameter validation failed (e.g. caller
                passed an unknown kwarg, exceeded URL count / length limits,
                or used a value outside the documented range).
            OctenAPIError: API request failed or response parsing failed.
            OctenTimeoutError: ``request_timeout`` elapsed before the server
                replied.
        """
        from octen.models.extract import ExtractRequest, ExtractResponse
        from octen.utils.constants import ENDPOINT_EXTRACT

        request = self._build_request(
            ExtractRequest,
            "extract",
            urls=urls,
            format=format,
            max_age_seconds=max_age_seconds,
            query=query,
            timeout=timeout,
            include_images=include_images,
            include_videos=include_videos,
            include_audio=include_audio,
            mode=mode,
            include_links=include_links,
            include_html=include_html,
            include_brand=include_brand,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_EXTRACT,
            json=json_body(request, exclude_none=True),
            timeout=request_timeout,
        )

        return self._parse_response(ExtractResponse, "extract", response_data)

    async def simple_extract(
        self, url: str, request_timeout: Optional[float] = None
    ):
        """Async simplified extract for a single URL."""
        return await self.extract(urls=[url], request_timeout=request_timeout)


class AsyncPlaceSearchResource(PlaceSearchResource):
    """Async Place Search API resource.

    Mirrors :class:`~octen.resources.place_search.PlaceSearchResource` but uses
    the async HTTP client. The signature is intentionally explicit (no
    ``*args`` / ``**kwargs``) so caller typos fail fast at the SDK boundary.
    """

    async def search(
        self,
        query: str,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        radius: Optional[int] = None,
        user_location: Optional[UserLocation] = None,
        places: Optional[PlacesOptions] = None,
        web_search: Optional[PlaceWebSearchOptions] = None,
        timeout: Optional[float] = None,
    ) -> PlaceSearchResponse:
        """Find real-world places asynchronously.

        Parameters identical to the synchronous
        :meth:`~octen.resources.place_search.PlaceSearchResource.search`.
        """
        from octen.utils.constants import ENDPOINT_PLACE_SEARCH
        from octen.models.place_search import PlaceSearchRequest, PlaceSearchResponse

        request = self._build_request(
            PlaceSearchRequest,
            "place_search",
            query=query,
            latitude=latitude,
            longitude=longitude,
            radius=radius,
            user_location=user_location,
            places=places,
            web_search=web_search,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_PLACE_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            PlaceSearchResponse, "place_search", response_data
        )


class AsyncDesignSearchResource(DesignSearchResource):
    """Async Design Search API resource.

    Mirrors :class:`~octen.resources.design_search.DesignSearchResource` but
    uses the async HTTP client.
    """

    async def search(
        self,
        query: Optional[str] = None,
        images: Optional[Union[DesignImageOptions, Dict[str, Any]]] = None,
        web_search: Optional[Union[DesignWebSearchOptions, Dict[str, Any]]] = None,
        timeout: Optional[float] = None,
    ):
        """Find design references asynchronously.

        Signature copied parameter for parameter from
        :meth:`~octen.resources.design_search.DesignSearchResource.search`.
        """
        from octen.models.design_search import DesignSearchRequest, DesignSearchResponse
        from octen.utils.constants import ENDPOINT_DESIGN_SEARCH

        request = self._build_request(
            DesignSearchRequest,
            "design_search",
            query=query,
            images=images,
            web_search=web_search,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_DESIGN_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(DesignSearchResponse, "design_search", response_data)


class AsyncImageSearchResource(ImageSearchResource):
    """Async Image Search API resource.

    Mirrors :class:`~octen.resources.image_search.ImageSearchResource` but uses
    the async HTTP client. The signature is intentionally explicit (no
    ``*args`` / ``**kwargs``) so caller typos fail fast at the SDK boundary.
    """

    async def search(
        self,
        query: Optional[str] = None,
        image_url: Optional[str] = None,
        inputs: Optional[List[Dict[str, Any]]] = None,
        *,
        count: Optional[int] = None,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        safesearch: Optional[str] = None,
        user_location: Optional[UserLocation] = None,
        timeout: Optional[float] = None,
    ):
        """Execute an image search asynchronously.

        Parameters identical to the
        synchronous
        :meth:`~octen.resources.image_search.ImageSearchResource.search`;
        requires ``await``.
        """
        from octen.models.image_search import ImageSearchRequest, ImageSearchResponse
        from octen.utils.constants import ENDPOINT_IMAGE_SEARCH

        built_inputs = _build_image_inputs(query, image_url, inputs)

        request = self._build_request(
            ImageSearchRequest,
            "image search",
            inputs=built_inputs,
            count=count,
            include_domains=include_domains,
            exclude_domains=exclude_domains,
            safesearch=safesearch,
            user_location=user_location,
        )

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_IMAGE_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            ImageSearchResponse, "image search", response_data
        )


class AsyncVideoSearchResource(VideoSearchResource):
    """Async Video Search API resource (invite-only beta).

    Mirrors :class:`~octen.resources.video_search.VideoSearchResource` but uses
    the async HTTP client. The signature is intentionally explicit (no
    ``*args`` / ``**kwargs``) so caller typos fail fast at the SDK boundary.
    """

    async def search(
        self,
        query: str,
        count: Optional[int] = None,
        time_range: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        safesearch: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        """In Beta. Contact us to request beta access.

        Execute a video search asynchronously. Parameters identical to the
        synchronous
        :meth:`~octen.resources.video_search.VideoSearchResource.search`;
        requires ``await``.
        """
        from octen.models.video_search import VideoSearchRequest, VideoSearchResponse
        from octen.utils.constants import ENDPOINT_VIDEO_SEARCH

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

        response_data = await self._client.request(
            method="POST",
            endpoint=ENDPOINT_VIDEO_SEARCH,
            json=json_body(request, exclude_none=True),
            timeout=timeout,
        )

        return self._parse_response(
            VideoSearchResponse, "video search", response_data
        )



_M = TypeVar("_M")


class AsyncSearchAgentResource(SearchAgentResource):
    """Async Search Agent API (``client.search_agent``). Same arguments and rules as the sync resource."""

    async def _send(self, call: _MonitorCall, model: Type[_M]) -> _M:  # type: ignore[override]
        data = await cast(AsyncHTTPClient, self._client).request(
            method=call.method,
            endpoint=call.endpoint,
            json=call.json,
            params=call.params,
            timeout=call.timeout,
            idempotent=call.idempotent,
        )
        return self._parse_response(model, call.operation, data)

    async def create(  # type: ignore[override]
        self,
        messages: List[Union[Dict[str, Any], Any]],
        tier: Optional[str] = None,
        response_format: Optional[Union[Dict[str, Any], Any]] = None,
        previous_task_id: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> SearchAgentResponse:
        fields = {"messages": messages, "tier": tier, "response_format": response_format,
                  "previous_task_id": previous_task_id}
        return await self._send(self._create_call(fields, timeout), SearchAgentResponse)

    async def get(self, task_id: str, timeout: Optional[float] = None) -> SearchAgentTask:  # type: ignore[override]
        return await self._send(self._get_call(task_id, timeout), SearchAgentTask)


class AsyncMonitorsResource(MonitorsResource):
    """Async Monitor API (``client.monitors``). Same arguments and rules as the sync resource."""

    async def _send(self, call: _MonitorCall, model: Type[_M]) -> _M:  # type: ignore[override]
        data = await cast(AsyncHTTPClient, self._client).request(
            method=call.method,
            endpoint=call.endpoint,
            json=call.json,
            params=call.params,
            timeout=call.timeout,
            idempotent=call.idempotent,
        )
        return self._parse_response(model, call.operation, data)

    async def create(  # type: ignore[override]
        self,
        type: str,
        topic: Optional[Union[Dict[str, Any], Any]] = None,
        page: Optional[Union[Dict[str, Any], Any]] = None,
        name: Optional[str] = None,
        condition: Optional[str] = None,
        schedule: Optional[Union[Dict[str, Any], Any]] = None,
        webhook: Optional[Union[Dict[str, Any], Any]] = None,
        email: Optional[Union[Dict[str, Any], Any]] = None,
        metadata: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> MonitorResponse:
        fields = {"type": type, "topic": topic, "page": page, "name": name, "condition": condition,
                  "schedule": schedule, "webhook": webhook, "email": email, "metadata": metadata}
        return await self._send(self._create_call(fields, timeout), MonitorResponse)

    async def list(  # type: ignore[override]
        self,
        status: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        name: Optional[str] = None,
        page_no: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> MonitorListResponse:
        return await self._send(self._list_call(status, limit, cursor, name, page_no, timeout), MonitorListResponse)

    async def get(self, monitor_id: str, timeout: Optional[float] = None) -> MonitorResponse:  # type: ignore[override]
        return await self._send(self._get_call(monitor_id, timeout), MonitorResponse)

    async def update(  # type: ignore[override]
        self,
        monitor_id: str,
        *,
        status: Any = NOT_GIVEN,
        name: Any = NOT_GIVEN,
        type: Any = NOT_GIVEN,
        condition: Any = NOT_GIVEN,
        topic: Any = NOT_GIVEN,
        page: Any = NOT_GIVEN,
        schedule: Any = NOT_GIVEN,
        webhook: Any = NOT_GIVEN,
        email: Any = NOT_GIVEN,
        metadata: Any = NOT_GIVEN,
        timeout: Optional[float] = None,
    ) -> MonitorResponse:
        fields = {"status": status, "name": name, "type": type, "condition": condition, "topic": topic,
                  "page": page, "schedule": schedule, "webhook": webhook, "email": email, "metadata": metadata}
        return await self._send(self._update_call(monitor_id, fields, timeout), MonitorResponse)

    async def delete(self, monitor_id: str, timeout: Optional[float] = None) -> MonitorDeleteResponse:  # type: ignore[override]
        return await self._send(self._delete_call(monitor_id, timeout), MonitorDeleteResponse)

    async def trigger(self, monitor_id: str, timeout: Optional[float] = None) -> MonitorTriggerResponse:  # type: ignore[override]
        return await self._send(self._trigger_call(monitor_id, timeout), MonitorTriggerResponse)

    async def list_runs(  # type: ignore[override]
        self,
        monitor_id: str,
        status: Optional[str] = None,
        order_by: Optional[str] = None,
        only_changes: None = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        *,
        only_changed: Optional[bool] = None,
        only_notified: Optional[bool] = None,
    ) -> MonitorRunListResponse:
        call = self._list_runs_call(monitor_id, status, order_by, only_changes, only_changed, only_notified, limit,
                                    cursor, timeout)
        return await self._send(call, MonitorRunListResponse)

    async def get_run(self, monitor_id: str, run_id: str, timeout: Optional[float] = None) -> MonitorRunResponse:  # type: ignore[override]
        return await self._send(self._get_run_call(monitor_id, run_id, timeout), MonitorRunResponse)

    async def list_events(  # type: ignore[override]
        self,
        monitor_id: str,
        run_id: Optional[str] = None,
        order_by: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> MonitorEventListResponse:
        return await self._send(self._list_events_call(monitor_id, run_id, order_by, limit, cursor, timeout), MonitorEventListResponse)

class AsyncOcten:
    """Octen API asynchronous client

    Provides async access to Octen API with search, embedding, chat, and
    extract capabilities.

    Attributes:
        search: Async Search API resource
        embedding: Async Embedding API resource
        vl_embedding: Async VL (multimodal) Embedding API resource
        chat: Async Chat API resource
        extract: Async Extract API resource
        place_search: Async Place Search API resource
        image_search: Async Image Search API resource
        video_search: Async Video Search API resource (invite-only beta)
        design_search: Async Design Search API resource

    Example:
        Basic usage::

            import asyncio
            from octen import AsyncOcten

            async def main():
                # Using async context manager (recommended)
                async with AsyncOcten(api_key="your-api-key") as client:
                    # Async search
                    response = await client.search.search("Python", count=5)
                    for result in response.results:
                        print(result['title'])

                    # Async embedding
                    embedding = await client.embedding.create("Hello")
                    vector = embedding.get_first_embedding()

            asyncio.run(main())

        Concurrent requests::

            async def main():
                async with AsyncOcten(api_key="your-api-key") as client:
                    # Execute multiple requests concurrently
                    search_task = client.search.search("AI")
                    embedding_task = client.embedding.create("Hello")

                    results, embeddings = await asyncio.gather(
                        search_task,
                        embedding_task
                    )

            asyncio.run(main())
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
        """Initialize async Octen client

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
        # Mirror the sync client: only fall back to env var when api_key is
        # None, so an explicit api_key="" cannot silently authenticate via a
        # shell-set OCTEN_API_KEY.
        if api_key is None:
            api_key = os.environ.get("OCTEN_API_KEY")
        if not api_key:
            from .core.exceptions import OctenAuthenticationError
            raise OctenAuthenticationError(
                "No API key provided. Pass a non-empty api_key or set the "
                "OCTEN_API_KEY environment variable."
            )

        # Same precedence as the sync client: unset leaves the endpoint
        # defaults alone, explicit applies to chat too.
        http_timeout = DEFAULT_TIMEOUT if timeout is None else timeout
        chat_timeout = DEFAULT_CHAT_TIMEOUT if timeout is None else timeout

        # Create async HTTP client
        self._http_client = AsyncHTTPClient(
            base_url=base_url,
            api_key=api_key,
            timeout=http_timeout,
            max_retries=max_retries,
            http2=http2,
            retry_after_send=retry_after_send,
        )

        # Initialize async resources
        self.search = AsyncSearchResource(self._http_client)
        self.embedding = AsyncEmbeddingResource(self._http_client)
        self.vl_embedding = AsyncVLEmbeddingResource(self._http_client)
        self.chat = AsyncChatResource(self._http_client, default_timeout=chat_timeout)
        self.extract = AsyncExtractResource(self._http_client)
        self.place_search = AsyncPlaceSearchResource(self._http_client)
        self.image_search = AsyncImageSearchResource(self._http_client)
        self.video_search = AsyncVideoSearchResource(self._http_client)
        self.design_search = AsyncDesignSearchResource(self._http_client)
        self.monitors = AsyncMonitorsResource(self._http_client)
        self.search_agent = AsyncSearchAgentResource(self._http_client)

    async def close(self):
        """Close client and release connection pool resources

        Should be called manually when not using async context manager.
        """
        await self._http_client.close()

    async def __aenter__(self):
        """Support async context manager protocol"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Automatically close client when exiting async context manager"""
        await self.close()
        return False

    def __repr__(self) -> str:
        """Return string representation of client"""
        return f"AsyncOcten(base_url={self._http_client.base_url!r})"
