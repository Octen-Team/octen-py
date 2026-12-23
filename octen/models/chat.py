"""Chat API data models"""

# `Annotated` landed in typing on 3.9; this package still declares 3.8.
# typing_extensions re-exports it and is already a hard dependency of
# pydantic, so importing it from there costs nothing and keeps the
# floor we advertise actually importable.
from collections.abc import Mapping
from typing import Optional, List, Dict, Any, Union
from typing_extensions import Annotated
from pydantic import Field, StringConstraints, field_validator, model_validator, model_serializer
from .base import OctenBaseModel
from .search import HighlightOptions, FullContentOptions
from ..core.exceptions import OctenAPIError
from ..utils.constants import (
    REASONING_EFFORTS,
    RESPONSE_FORMAT_TYPES,
    SAFESEARCH_OPTIONS,
    TIME_BASIS_OPTIONS,
    TIME_RANGE_OPTIONS,
    FORMAT_OPTIONS,
    VERBOSITY_OPTIONS,
    TOOL_CHOICE_KEYWORDS,
)


# Domain / text filter entries are capped at 30 characters each by the API.
# Domains and text filters have different ceilings — 60 characters for a
# hostname, 30 for a substring match — so they cannot share one type. They
# did, at 30, which refused every domain longer than that.
_FilterStr = Annotated[str, StringConstraints(max_length=30)]
_DomainStr = Annotated[str, StringConstraints(max_length=60)]


# ============================================================
# Request Models
# ============================================================


class CacheControl(OctenBaseModel):
    """Prompt-caching directive attached to a content block.

    Attributes:
        type: Cache type. Currently only ``"ephemeral"``.
        ttl: Cache time-to-live. Either ``"5m"`` (default) or ``"1h"``.
    """

    type: str = Field("ephemeral", description="Cache type (currently only 'ephemeral')")
    ttl: str = Field("5m", description="Cache TTL: 5m/1h")

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v != "ephemeral":
            raise ValueError("cache_control.type must be 'ephemeral'")
        return v

    @field_validator("ttl")
    @classmethod
    def validate_ttl(cls, v: str) -> str:
        if v not in {"5m", "1h"}:
            raise ValueError("cache_control.ttl must be one of {'5m', '1h'}")
        return v


class ChatContentBlock(OctenBaseModel):
    """A single content block within a multimodal message.

    Attributes:
        type: Block type. One of ``"text"``, ``"image"``, ``"image_url"``.
        text: Text content (for ``type="text"``).
        image: Image payload (for ``type="image"``).
        image_url: Image URL payload (for ``type="image_url"``).
        cache_control: Optional prompt-caching directive for this block.
    """

    type: str = Field(..., description="Block type: text/image/image_url")
    text: Optional[str] = Field(None, description="Text content")
    image: Optional[Any] = Field(None, description="Image payload")
    image_url: Optional[Any] = Field(None, description="Image URL payload")
    cache_control: Optional[CacheControl] = Field(None, description="Prompt-caching directive")


class ChatMessage(OctenBaseModel):
    """A single message in the conversation.

    Attributes:
        role: Message role. One of ``"system"``, ``"user"``, ``"assistant"``,
              ``"tool"``.
        content: Message content. Either a plain string (the common path) or a
                 list of :class:`ChatContentBlock` content blocks
                 (e.g. text + image, optionally with ``cache_control``).
        tool_call_id: ID of the tool call this message responds to
                      (only for ``role="tool"``).
        tool_calls: List of tool calls made by the assistant
                    (only for ``role="assistant"``).
    """

    role: str = Field(..., description="Message role: system/user/assistant/tool")
    content: Union[str, List[ChatContentBlock]] = Field(..., description="Message content")
    tool_call_id: Optional[str] = Field(None, description="Tool call ID for tool messages")
    tool_calls: Optional[List[Any]] = Field(None, description="Tool calls made by assistant")


class JSONSchema(OctenBaseModel):
    """JSON Schema definition for structured output.

    Attributes:
        name: Schema name (required).
        description: Optional schema description.
        strict: Whether the model output must strictly conform to the schema.
            Sent only when set.
        schema: The JSON Schema object.
    """

    name: str = Field(..., description="Schema name")
    description: Optional[str] = Field(None, description="Schema description")
    strict: Optional[bool] = Field(None, description="Strict schema enforcement")
    schema_: Optional[Dict[str, Any]] = Field(None, alias="schema", description="JSON Schema")

    @model_serializer
    def _serialize(self) -> Dict[str, Any]:
        # Always emit the OpenAI key `schema` (the field is `schema_` only to
        # avoid shadowing pydantic's BaseModel.schema); the API rejects schema_.
        out: Dict[str, Any] = {"name": self.name}
        if self.strict is not None:
            out["strict"] = self.strict
        if self.description is not None:
            out["description"] = self.description
        if self.schema_ is not None:
            out["schema"] = self.schema_
        return out


class ResponseFormat(OctenBaseModel):
    """Output format specification.

    Attributes:
        type: Format type. One of ``"text"``, ``"json_object"``, ``"json_schema"``.
        json_schema: Schema definition (required when ``type="json_schema"``).
    """

    type: str = Field(..., description="Format type: text/json_object/json_schema")
    json_schema: Optional[JSONSchema] = Field(None, description="JSON Schema (for json_schema type)")

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in RESPONSE_FORMAT_TYPES:
            raise ValueError(f"type must be one of {RESPONSE_FORMAT_TYPES}")
        return v


class ToolFunction(OctenBaseModel):
    """Function definition for a function tool.

    Attributes:
        name: Function name.
        description: Brief description of what the function does.
        parameters: JSON Schema describing the function's parameters.
        strict: Whether to enforce strict schema adherence on arguments.
    """

    name: str = Field(..., description="Function name")
    description: Optional[str] = Field(None, description="Function description")
    parameters: Optional[Dict[str, Any]] = Field(None, description="JSON Schema for parameters")
    strict: bool = Field(False, description="Strict schema enforcement")


class Tool(OctenBaseModel):
    """A function tool available to the model.

    Attributes:
        type: Tool type (always ``"function"``).
        function: Function definition.
    """

    type: str = Field("function", description="Tool type (function)")
    function: ToolFunction = Field(..., description="Function definition")


class WebSearchOptions(OctenBaseModel):
    """Per-search options shared by the built-in server search tools
    (spec component ``WebSearchOptions``).

    Both ``octen_search`` and ``octen_broad_search`` compose these options
    into their ``parameters``; shared here so the two tools never drift.
    Fields left unset are omitted from the request body (server defaults apply).

    Attributes:
        count: Number of results to retrieve per search, range 1-100.
        include_domains: Restrict results to these domains.
        exclude_domains: Exclude these domains from results.
        include_text: Only return pages containing these texts (max 5).
        exclude_text: Exclude pages containing these texts (max 5).
        language: Languages to filter results by (list of ISO 639-1 codes).
        time_basis: Time field to filter on (``"auto"``, ``"published"``,
                    ``"crawled"``).
        time_range: Relative time window (day/week/month/year or d/w/m/y).
        start_time: Earliest result time (ISO 8601).
        end_time: Latest result time (ISO 8601).
        highlight: Highlight snippet options.
        format: Content format (``"markdown"`` or ``"text"``).
        safesearch: Safe search level (``"off"`` or ``"strict"``).
        full_content: Full page content options.
        include_images: Whether to include images in results.
    """

    count: Optional[int] = Field(None, ge=1, le=100, description="Number of results per search")
    include_domains: Optional[List[_DomainStr]] = Field(
        None, max_length=1200, description="Restrict to domains (max 1200, each ≤60 chars)"
    )
    exclude_domains: Optional[List[_DomainStr]] = Field(
        None, max_length=1200, description="Exclude domains (max 1200, each ≤60 chars)"
    )
    include_text: Optional[List[_FilterStr]] = Field(
        None, max_length=5, description="Must-include text filters (max 5)"
    )
    exclude_text: Optional[List[_FilterStr]] = Field(
        None, max_length=5, description="Must-exclude text filters (max 5)"
    )
    language: Optional[List[str]] = Field(
        None,
        description=(
            "Languages to filter results by, as a list of ISO 639-1 codes "
            '(e.g. ["en", "ja"]). Supported: ar, de, en, es, fr, hi, id, it, '
            "ja, ko, nl, pl, pt, ru, th, tr, vi, zh. Empty/omitted = no "
            "language filter. See https://localizely.com/iso-639-1-list/"
        ),
    )
    time_basis: Optional[str] = Field(None, description="Time basis: auto/published/crawled")
    time_range: Optional[str] = Field(
        None, description="Relative time window: day/week/month/year or d/w/m/y"
    )
    start_time: Optional[str] = Field(None, description="Start time (ISO 8601)")
    end_time: Optional[str] = Field(None, description="End time (ISO 8601)")
    highlight: Optional[HighlightOptions] = Field(None, description="Highlight options")
    format: Optional[str] = Field(None, description="Format: markdown/text")
    safesearch: Optional[str] = Field(None, description="Safe search: off/strict")
    full_content: Optional[FullContentOptions] = Field(None, description="Full content options")
    include_images: Optional[bool] = Field(
        None, description="Whether to include images in results"
    )

    @model_validator(mode="before")
    @classmethod
    def _refuse_topic(cls, data: Any) -> Any:
        # Extra fields pass through, but topic was removed from the API and must not.
        if isinstance(data, Mapping) and "topic" in data:
            raise ValueError("topic is no longer supported")
        return data

    @field_validator("time_basis")
    @classmethod
    def validate_time_basis(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in TIME_BASIS_OPTIONS:
            raise ValueError(f"time_basis must be one of {TIME_BASIS_OPTIONS}")
        return v

    @field_validator("time_range")
    @classmethod
    def validate_time_range(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in TIME_RANGE_OPTIONS:
            raise ValueError(f"time_range must be one of {TIME_RANGE_OPTIONS}")
        return v

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in FORMAT_OPTIONS:
            raise ValueError(f"format must be one of {FORMAT_OPTIONS}")
        return v

    @field_validator("safesearch")
    @classmethod
    def validate_safesearch(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in SAFESEARCH_OPTIONS:
            raise ValueError(f"safesearch must be one of {SAFESEARCH_OPTIONS}")
        return v


class OctenSearchToolParameters(WebSearchOptions):
    """Parameters for the built-in ``octen_search`` server tool:
    ``max_searches`` plus the shared :class:`WebSearchOptions`.

    Attributes:
        max_searches: Maximum number of search calls the model may issue
                      (default 5).
        (all other attributes inherited from WebSearchOptions)
    """

    max_searches: Optional[int] = Field(5, ge=1, description="Max number of searches")


class OctenBroadSearchToolParameters(WebSearchOptions):
    """Parameters for the built-in ``octen_broad_search`` server tool:
    ``max_queries`` plus the shared :class:`WebSearchOptions` (applied to
    every generated sub-query).

    Attributes:
        max_queries: Upper bound on the number of sub-queries, not a target
                     (1-30, default 10).
        (all other attributes inherited from WebSearchOptions)
    """

    max_queries: Optional[int] = Field(
        None,
        ge=1,
        le=30,
        description="Upper bound on the number of sub-queries, not a target (1-30)",
    )


class OctenSearchTool(OctenBaseModel):
    """The built-in ``octen_search`` server tool.

    Enabling web search is done by adding this tool to the ``tools`` array;
    the old top-level ``web_search`` parameter is no longer supported.

    Attributes:
        type: Tool type (always ``"octen_search"``).
        parameters: Search configuration.
    """

    type: str = Field("octen_search", description="Tool type (octen_search)")
    parameters: Optional[OctenSearchToolParameters] = Field(
        None, description="octen_search parameters"
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v != "octen_search":
            raise ValueError("OctenSearchTool.type must be 'octen_search'")
        return v


class OctenBroadSearchTool(OctenBaseModel):
    """The built-in ``octen_broad_search`` server tool.

    Fans the search out into up to ``max_queries`` sub-queries (broad
    multi-angle search), a peer of :class:`OctenSearchTool` in the ``tools``
    array. Search results are returned in ``search_results`` on the response.

    Attributes:
        type: Tool type (always ``"octen_broad_search"``).
        parameters: Broad search configuration.
    """

    type: str = Field("octen_broad_search", description="Tool type (octen_broad_search)")
    parameters: Optional[OctenBroadSearchToolParameters] = Field(
        None, description="octen_broad_search parameters"
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v != "octen_broad_search":
            raise ValueError("OctenBroadSearchTool.type must be 'octen_broad_search'")
        return v


# Union accepted by the ``tools`` array: a function tool, the octen_search
# server tool, or the octen_broad_search server tool (discriminated by `type`).
ChatTool = Union[Tool, OctenSearchTool, OctenBroadSearchTool]


class Reasoning(OctenBaseModel):
    """Reasoning configuration.

    Attributes:
        effort: Reasoning effort level. One of ``"xhigh"``, ``"high"``,
                ``"medium"``, ``"low"``, ``"minimal"``, ``"none"``.
        max_tokens: Maximum tokens budget for reasoning (min 1024).
    """

    effort: Optional[str] = Field(None, description="Reasoning effort")
    max_tokens: Optional[int] = Field(None, ge=1024, description="Max reasoning tokens (min 1024)")

    @field_validator("effort")
    @classmethod
    def validate_effort(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in REASONING_EFFORTS:
            raise ValueError(f"effort must be one of {REASONING_EFFORTS}")
        return v


class ChatRequest(OctenBaseModel):
    """Chat API request model (``/v1/chat/completions``).

    Web search is enabled by passing an :class:`OctenSearchTool` in ``tools``;
    the old ``web_search`` / ``web_search_options`` parameters were removed.

    Attributes:
        model: Model ID (e.g. ``"openai/gpt-5.4"``).
        messages: Conversation history.
        stream: If ``True``, stream the response as SSE events.
        max_tokens: Maximum number of output tokens.
        max_completion_tokens: Alternative max-token parameter.
        temperature: Sampling temperature [0, 2].
        top_p: Nucleus sampling probability (0, 1].
        top_k: Top-k sampling.
        min_p: Minimum probability cutoff [0, 1].
        top_a: Top-a sampling [0, 1].
        repetition_penalty: Repetition penalty (0, 2].
        frequency_penalty: Frequency penalty [-2, 2].
        presence_penalty: Presence penalty [-2, 2].
        stop: Stop sequences.
        seed: Reproducibility seed.
        logprobs: Whether to return log probabilities.
        top_logprobs: Number of top log-prob tokens to return [0, 20].
        logit_bias: Token ID to bias mapping.
        user: Opaque user identifier for monitoring.
        previous_response_id: ID of a previous response to continue from.
        verbosity: Output verbosity (``"low"``, ``"medium"``, ``"high"``).
        parallel_tool_calls: Whether to allow parallel tool calls (default True).
        response_format: Output format specification.
        reasoning: Reasoning configuration.
        tools: List of tools available to the model (function, octen_search,
               and/or octen_broad_search).
        tool_choice: Tool selection strategy or specific tool.
    """

    model: str = Field(..., description="Model ID")
    messages: List[ChatMessage] = Field(..., min_length=1, description="Conversation history")
    stream: Optional[bool] = Field(None, description="Enable SSE streaming")
    max_tokens: Optional[int] = Field(None, ge=1, description="Max output tokens")
    max_completion_tokens: Optional[int] = Field(None, ge=1, description="Max completion tokens")
    temperature: Optional[float] = Field(None, ge=0, le=2, description="Temperature [0,2]")
    top_p: Optional[float] = Field(None, gt=0, le=1, description="Top-p (0,1]")
    top_k: Optional[int] = Field(None, ge=0, description="Top-k")
    min_p: Optional[float] = Field(None, ge=0, le=1, description="Min-p [0,1]")
    top_a: Optional[float] = Field(None, ge=0, le=1, description="Top-a [0,1]")
    repetition_penalty: Optional[float] = Field(
        None, gt=0, le=2, description="Repetition penalty (0,2]"
    )
    frequency_penalty: Optional[float] = Field(None, ge=-2, le=2, description="Frequency penalty")
    presence_penalty: Optional[float] = Field(None, ge=-2, le=2, description="Presence penalty")
    stop: Optional[List[str]] = Field(None, description="Stop sequences")
    seed: Optional[int] = Field(None, description="Reproducibility seed")
    logprobs: Optional[bool] = Field(None, description="Return log probabilities")
    top_logprobs: Optional[int] = Field(None, ge=0, le=20, description="Top log-prob tokens [0,20]")
    logit_bias: Optional[Dict[str, float]] = Field(None, description="Token bias map")
    user: Optional[str] = Field(None, description="Opaque user identifier")
    previous_response_id: Optional[str] = Field(None, description="Previous response id")
    verbosity: Optional[str] = Field(None, description="Verbosity: low/medium/high")
    parallel_tool_calls: Optional[bool] = Field(None, description="Allow parallel tool calls")
    response_format: Optional[ResponseFormat] = Field(None, description="Response format")
    reasoning: Optional[Reasoning] = Field(None, description="Reasoning configuration")
    tools: Optional[List[ChatTool]] = Field(None, description="Available tools")
    tool_choice: Optional[Union[str, Dict[str, Any]]] = Field(None, description="Tool choice")

    @field_validator("verbosity")
    @classmethod
    def validate_verbosity(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VERBOSITY_OPTIONS:
            raise ValueError(f"verbosity must be one of {VERBOSITY_OPTIONS}")
        return v

    @field_validator("tool_choice")
    @classmethod
    def validate_tool_choice(
        cls, v: Optional[Union[str, Dict[str, Any]]]
    ) -> Optional[Union[str, Dict[str, Any]]]:
        if isinstance(v, str) and v not in TOOL_CHOICE_KEYWORDS:
            raise ValueError(f"tool_choice string must be one of {TOOL_CHOICE_KEYWORDS} or a dict")
        return v


# ============================================================
# Response Models
# ============================================================


class SearchItem(OctenBaseModel):
    """A single search result item.

    Attributes:
        title: Page title.
        url: Page URL.
        highlight: Highlighted snippet.
        full_content: Full page content (when requested).
        authors: Author information.
        time_published: Publication time (ISO 8601).
        time_last_crawled: Last crawl time (ISO 8601).
    """

    title: str = Field(..., description="Page title")
    url: str = Field(..., description="Page URL")
    highlight: Optional[str] = Field(None, description="Highlighted snippet")
    full_content: Optional[str] = Field(None, description="Full page content")
    authors: Optional[str] = Field(None, description="Authors")
    time_published: Optional[str] = Field(None, description="Published time (ISO 8601)")
    time_last_crawled: Optional[str] = Field(None, description="Last crawled time (ISO 8601)")


class ChatSearchResult(OctenBaseModel):
    """Search results for a single query (within a chat response).

    Attributes:
        query: The search query that produced these results.
        results: List of result items.
    """

    query: str = Field(..., description="Search query")
    results: List[SearchItem] = Field(default_factory=list, description="Result items")


class PromptTokensDetails(OctenBaseModel):
    """Breakdown of prompt token usage.

    Attributes:
        cached_tokens: Prompt tokens served from cache.
        cache_write_tokens: Prompt tokens written to cache.
    """

    cached_tokens: Optional[int] = Field(None, description="Cached prompt tokens")
    cache_write_tokens: Optional[int] = Field(None, description="Cache-write prompt tokens")


class CompletionTokensDetails(OctenBaseModel):
    """Breakdown of completion token usage.

    Attributes:
        reasoning_tokens: Tokens consumed by reasoning (chain-of-thought).
    """

    reasoning_tokens: Optional[int] = Field(None, description="Reasoning token count")


class Usage(OctenBaseModel):
    """Token usage statistics.

    Attributes:
        prompt_tokens: Number of tokens in the prompt.
        completion_tokens: Number of tokens in the completion.
        total_tokens: Total tokens used.
        num_search_queries: Number of web search queries executed.
        full_content_tokens: Tokens consumed by full page content.
        prompt_tokens_details: Cache breakdown of prompt tokens.
        completion_tokens_details: Reasoning breakdown of completion tokens.
    """

    prompt_tokens: int = Field(0, description="Prompt token count")
    completion_tokens: int = Field(0, description="Completion token count")
    total_tokens: int = Field(0, description="Total token count")
    num_search_queries: Optional[int] = Field(None, description="Number of search queries")
    full_content_tokens: Optional[int] = Field(None, description="Full content token count")
    prompt_tokens_details: Optional[PromptTokensDetails] = Field(
        None, description="Prompt token breakdown"
    )
    completion_tokens_details: Optional[CompletionTokensDetails] = Field(
        None, description="Completion token breakdown"
    )


def _coerce_usage(raw: Any, request_id: Optional[str]) -> Usage:
    """Coerce a raw usage dict into a ``Usage`` model, raising OctenAPIError on drift."""
    if not isinstance(raw, dict):
        raise OctenAPIError(
            f"usage is {type(raw).__name__}, expected object. Inspect the raw payload.",
            request_id=request_id,
        )
    try:
        return Usage(**raw)
    except Exception as e:
        raise OctenAPIError(
            f"usage malformed: {e}. Inspect the raw payload.",
            request_id=request_id,
        ) from e


def _extract_usage(
    model_extra: Optional[Dict[str, Any]],
    meta: Optional[Dict[str, Any]],
    request_id: Optional[str],
) -> Optional[Usage]:
    """Resolve token usage from the new top-level ``usage`` field, falling back
    to the legacy ``meta.usage`` shape. Both ChatCompletion and StreamEvent use
    this so the two surfaces stay consistent.
    """
    raw = (model_extra or {}).get("usage")
    if raw is None and isinstance(meta, dict):
        raw = meta.get("usage")
    if raw is None:
        return None
    return _coerce_usage(raw, request_id)


class ToolCallFunction(OctenBaseModel):
    """Function call details within a tool call.

    Attributes:
        name: Function name.
        arguments: JSON-encoded function arguments.
    """

    name: Optional[str] = Field(None, description="Function name")
    arguments: Optional[str] = Field(None, description="JSON-encoded arguments")


class ToolCallItem(OctenBaseModel):
    """A tool call made by the model.

    Attributes:
        id: Unique tool call ID.
        type: Tool type (e.g. ``"function"``).
        function: Function call details.
    """

    id: Optional[str] = Field(None, description="Tool call ID")
    type: str = Field("function", description="Tool type")
    function: ToolCallFunction = Field(default_factory=ToolCallFunction, description="Function call")


class URLCitation(OctenBaseModel):
    """A URL citation referenced by an annotation.

    Attributes:
        url: Cited URL.
        title: Cited page title.
        start_index: Start character index in the message content.
        end_index: End character index in the message content.
    """

    url: Optional[str] = Field(None, description="Cited URL")
    title: Optional[str] = Field(None, description="Cited page title")
    start_index: Optional[int] = Field(None, description="Start character index")
    end_index: Optional[int] = Field(None, description="End character index")


class Annotation(OctenBaseModel):
    """An annotation attached to an assistant message.

    Attributes:
        type: Annotation type (e.g. ``"url_citation"``).
        url_citation: URL citation payload (for ``type="url_citation"``).
    """

    type: Optional[str] = Field(None, description="Annotation type")
    url_citation: Optional[URLCitation] = Field(None, description="URL citation payload")


class ReasoningDetail(OctenBaseModel):
    """A structured reasoning detail emitted alongside the answer.

    Attributes:
        format: Detail format identifier.
        index: Ordering index.
        type: Detail type (``"reasoning.text"``, ``"reasoning.summary"``,
              ``"reasoning.encrypted"``).
        text: Reasoning text (for text details).
        summary: Reasoning summary (for summary details).
        data: Encrypted reasoning payload (for encrypted details).
    """

    format: Optional[str] = Field(None, description="Detail format")
    index: Optional[int] = Field(None, description="Ordering index")
    type: Optional[str] = Field(None, description="Detail type")
    text: Optional[str] = Field(None, description="Reasoning text")
    summary: Optional[str] = Field(None, description="Reasoning summary")
    data: Optional[str] = Field(None, description="Encrypted reasoning data")


class AssistantMessage(OctenBaseModel):
    """The assistant's response message.

    Attributes:
        role: Always ``"assistant"``.
        content: Text content of the response.
        reasoning: Chain-of-thought reasoning (when available). Replaces the
                   legacy ``reasoning_content`` field; the :attr:`reasoning`
                   accessor still falls back to ``reasoning_content`` if a
                   server returns the old shape (retained via ``extra="allow"``).
        reasoning_details: Structured reasoning details.
        refusal: Refusal message (when the model declines to respond).
        tool_calls: Tool calls made by the model.
        annotations: Citation/annotation metadata (e.g. url_citation).
    """

    role: str = Field("assistant", description="Message role")
    content: Optional[str] = Field(None, description="Response content")
    reasoning: Optional[str] = Field(None, description="Chain-of-thought reasoning")
    reasoning_details: Optional[List[ReasoningDetail]] = Field(
        None, description="Structured reasoning details"
    )
    refusal: Optional[str] = Field(None, description="Refusal message")
    tool_calls: Optional[List[ToolCallItem]] = Field(None, description="Tool calls")
    annotations: Optional[List[Annotation]] = Field(None, description="Annotations")


class Choice(OctenBaseModel):
    """A completion choice.

    Attributes:
        index: Zero-based choice index.
        finish_reason: Why generation stopped (``"stop"``, ``"length"``,
                       ``"tool_calls"``, ``"content_filter"``, ``"error"``).
        message: The assistant's response message.
        logprobs: Log-probability details (when requested).
    """

    index: int = Field(0, description="Choice index")
    finish_reason: Optional[str] = Field(None, description="Finish reason")
    message: AssistantMessage = Field(..., description="Response message")
    logprobs: Optional[Any] = Field(None, description="Log-probability details")


class ChatCompletion(OctenBaseModel):
    """Non-streaming chat completion response.

    The Octen chat endpoint historically returned an OpenAI-style ``id`` field,
    but the current server returns ``request_id`` only. A model validator
    bridges both shapes so older fixtures (``id="chatcmpl-..."``) and live
    responses (``request_id="..."``) both parse. When only one of ``id`` /
    ``request_id`` is present in the payload, the other is filled from it;
    when both are present, both are kept as-is. When **both are absent**, a
    ``ValueError`` is raised — losing the correlation id entirely is almost
    always a server-side regression, and silently accepting it would erase the
    only field on-call uses to grep server logs.

    Attributes:
        id: Unique completion ID. Falls back to ``request_id`` when absent.
        request_id: Server-assigned request id (current wire field).
        model: Model used for generation.
        created: Unix timestamp of creation (epoch seconds).
        object: Object type (``"chat.completion"``).
        choices: List of generated choices.
        search_results: Web search results (present when the octen_search tool ran).
        meta: Metadata including usage statistics.
        warning: Optional warning message.
        citations: Citation string referencing search results.
    """

    id: Optional[str] = Field(None, description="Completion ID")
    request_id: Optional[str] = Field(None, description="Server-assigned request id")
    model: str = Field(..., description="Model used")
    created: Optional[int] = Field(None, description="Unix timestamp (epoch seconds)")
    object: Optional[str] = Field(None, description="Object type")
    choices: List[Choice] = Field(..., description="Generated choices")
    search_results: Optional[List[ChatSearchResult]] = Field(None, description="Web search results")
    meta: Optional[Dict[str, Any]] = Field(None, description="Metadata")
    warning: Optional[str] = Field(None, description="Warning message")
    citations: Optional[str] = Field(None, description="Citation string")

    @model_validator(mode="before")
    @classmethod
    def _bridge_id_and_request_id(cls, data: Any) -> Any:
        """Mirror ``request_id`` <-> ``id`` so either shape parses.

        Raises ``ValueError`` if both are absent — losing the correlation id
        entirely is almost always a server-side regression.
        """
        if not isinstance(data, dict):
            return data
        raw_id = data.get("id")
        raw_req = data.get("request_id")
        if raw_id is None and raw_req is None:
            raise ValueError(
                "ChatCompletion requires `id` or `request_id`; received neither. "
                "This usually indicates a server-side regression — inspect the raw payload."
            )
        if raw_id is None:
            data = {**data, "id": raw_req}
        elif raw_req is None:
            data = {**data, "request_id": raw_id}
        return data

    @property
    def usage(self) -> Optional[Usage]:
        """Token usage statistics — reads the top-level ``usage`` field (current
        protocol) and falls back to legacy ``meta.usage``.

        Raises:
            OctenAPIError: when ``usage`` is present but malformed
                (likely a server contract drift).
        """
        return _extract_usage(self.model_extra, self.meta, self.request_id)

    @property
    def text(self) -> str:
        """Convenience accessor for the first choice's content."""
        if self.choices and self.choices[0].message.content:
            return self.choices[0].message.content
        return ""

    @property
    def reasoning(self) -> Optional[str]:
        """Convenience accessor for the first choice's reasoning.

        Prefers the new ``reasoning`` field; falls back to a legacy
        ``reasoning_content`` field if the server still returns the old shape
        (retained via ``extra="allow"``).
        """
        if not self.choices:
            return None
        msg = self.choices[0].message
        if msg.reasoning is not None:
            return msg.reasoning
        # Legacy fallback: extra="allow" keeps unknown fields accessible.
        return getattr(msg, "reasoning_content", None)


# ============================================================
# Streaming Models
# ============================================================


class StreamDelta(OctenBaseModel):
    """Incremental content delta in a streaming chunk.

    Attributes:
        role: Role of the message being streamed (usually only in first chunk).
        content: Incremental text content.
        reasoning: Incremental reasoning content (replaces legacy
                   ``reasoning_content``; kept tolerant via ``extra="allow"``).
        refusal: Incremental refusal message.
        tool_calls: Incremental tool call data.
    """

    role: Optional[str] = Field(None, description="Message role (first chunk only)")
    content: Optional[str] = Field(None, description="Incremental content")
    reasoning: Optional[str] = Field(None, description="Incremental reasoning content")
    refusal: Optional[str] = Field(None, description="Incremental refusal message")
    tool_calls: Optional[List[Dict[str, Any]]] = Field(None, description="Incremental tool calls")


class StreamChoice(OctenBaseModel):
    """A streaming choice.

    Attributes:
        index: Zero-based choice index.
        delta: Incremental content for this chunk.
        finish_reason: Set on the final chunk (``"stop"``, ``"length"``, etc.).
    """

    index: int = Field(0, description="Choice index")
    delta: StreamDelta = Field(default_factory=StreamDelta, description="Incremental content")
    finish_reason: Optional[str] = Field(None, description="Finish reason (last chunk only)")


class StreamError(OctenBaseModel):
    """Error payload within a streaming event.

    Attributes:
        message: Human-readable error description.
        code: Numeric error code.
    """

    message: str = Field(..., description="Error message")
    code: int = Field(0, description="Error code")


class StreamEvent(OctenBaseModel):
    """A single SSE event from a streaming chat response.

    **Event types**:

    - ``"search_done"`` -- web search completed; inspect :attr:`search_results`
      and :attr:`citations`.
    - ``"content"`` -- incremental text chunk; inspect
      ``choices[0].delta.content`` (and ``choices[0].delta.reasoning``).
    - ``"finish"`` -- generation complete; inspect
      ``choices[0].finish_reason``.
    - ``"usage"`` -- token usage summary; inspect :attr:`usage`.
    - ``"error"`` -- in-stream error; :class:`~octen.core.exceptions.OctenStreamError`
      is raised after this event is yielded.

    The stream terminates with the ``data: [DONE]`` sentinel.

    Attributes:
        type: Event type string (see above).
        id: Completion ID.
        object: Object type string.
        created: Unix timestamp.
        model: Model used for generation.
        choices: List of streaming choices (present for content/finish events).
        search_results: Web search results (present in ``search_done`` event).
        meta: Metadata (present in ``usage`` event).
        citations: Citation string (present in ``search_done`` event).
        error: Error payload (present in ``error`` event).
    """

    type: Optional[str] = Field(None, description="Event type")
    id: Optional[str] = Field(None, description="Completion ID")
    object: Optional[str] = Field(None, description="Object type")
    created: Optional[int] = Field(None, description="Unix timestamp")
    model: Optional[str] = Field(None, description="Model used")
    choices: Optional[List[StreamChoice]] = Field(None, description="Streaming choices")
    search_results: Optional[List[ChatSearchResult]] = Field(None, description="Web search results")
    meta: Optional[Dict[str, Any]] = Field(None, description="Metadata")
    citations: Optional[str] = Field(None, description="Citation string")
    error: Optional[StreamError] = Field(None, description="Error payload")

    @property
    def usage(self) -> Optional[Usage]:
        """Token usage statistics (available on ``usage`` events) — reads the
        top-level ``usage`` field, falling back to legacy ``meta.usage``.

        Raises:
            OctenAPIError: when ``usage`` is present but malformed
                (likely a server contract drift).
        """
        return _extract_usage(self.model_extra, self.meta, getattr(self, "id", None))
