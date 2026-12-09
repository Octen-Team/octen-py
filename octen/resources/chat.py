"""Chat API resource wrapper"""

from typing import Optional, List, Dict, Any, Union, TYPE_CHECKING

from ..core.json_body import json_body
from .base import Resource
from ..models.chat import (
    ChatMessage,
    ResponseFormat,
    Tool,
    OctenSearchTool,
    OctenBroadSearchTool,
    Reasoning,
    ChatRequest,
    ChatCompletion,
)
from ..utils.constants import ENDPOINT_CHAT, DEFAULT_CHAT_TIMEOUT

if TYPE_CHECKING:
    from ..core.streaming import Stream


def _normalise_tool(tool: Any) -> Any:
    """Coerce a tool spec (dict or model) into the right tool model.

    Dispatches by ``type``: ``"octen_search"`` becomes an
    :class:`~octen.models.chat.OctenSearchTool`, ``"octen_broad_search"`` an
    :class:`~octen.models.chat.OctenBroadSearchTool`, everything else a
    :class:`~octen.models.chat.Tool` (function tool).
    """
    if isinstance(tool, dict):
        if tool.get("type") == "octen_search":
            return OctenSearchTool(**tool)
        if tool.get("type") == "octen_broad_search":
            return OctenBroadSearchTool(**tool)
        return Tool(**tool)
    return tool


class ChatResource(Resource):
    """Chat API resource.

    Provides access to the ``/v1/chat/completions`` endpoint supporting both
    non-streaming and streaming (SSE) responses.

    Web search is enabled by passing an ``octen_search`` (or
    ``octen_broad_search`` for broad multi-query search) tool in ``tools``
    (the legacy ``web_search`` parameter was removed).

    Example - non-streaming with web search::

        from octen.models.chat import OctenSearchTool, OctenSearchToolParameters

        response = client.chat.create(
            model="openai/gpt-5.4",
            messages=[ChatMessage(role="user", content="What's new today?")],
            tools=[OctenSearchTool(parameters=OctenSearchToolParameters(count=5))],
        )
        print(response.text)

    Example - streaming::

        for event in client.chat.create(
            model="openai/gpt-5.4",
            messages=[ChatMessage(role="user", content="Hello!")],
            stream=True,
        ):
            if event.type == "content" and event.choices:
                print(event.choices[0].delta.content or "", end="", flush=True)
    """

    def __init__(self, client, default_timeout: Optional[float] = None):
        """
        Args:
            client: HTTP client instance.
            default_timeout: Deadline for chat requests when the caller passes
                none. The client supplies ``DEFAULT_CHAT_TIMEOUT`` unless it was
                given an explicit timeout, in which case that wins — chat used
                to override it unconditionally.
        """
        super().__init__(client)
        self._default_timeout = (
            DEFAULT_CHAT_TIMEOUT if default_timeout is None else default_timeout
        )

    def create(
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
    ) -> Union[ChatCompletion, "Stream"]:
        """Create a chat completion.

        Args:
            messages: Conversation history. Each item may be a
                      :class:`~octen.models.chat.ChatMessage` or a plain dict
                      ``{"role": ..., "content": ...}``.
            model: Model ID (e.g. ``"openai/gpt-5.4"``).
            stream: If ``True``, return a
                    :class:`~octen.core.streaming.Stream` iterator of
                    :class:`~octen.models.chat.StreamEvent` objects.
                    If ``False`` (default), return a
                    :class:`~octen.models.chat.ChatCompletion`.
            max_tokens: Maximum number of output tokens.
            max_completion_tokens: Alternative max-token parameter.
            temperature: Sampling temperature in ``[0, 2]``.
            top_p: Nucleus sampling probability in ``(0, 1]``.
            top_k: Top-k sampling.
            min_p: Minimum probability cutoff in ``[0, 1]``.
            top_a: Top-a sampling in ``[0, 1]``.
            repetition_penalty: Repetition penalty in ``(0, 2]``.
            frequency_penalty: Repeat-word penalty in ``[-2, 2]``.
            presence_penalty: New-topic penalty in ``[-2, 2]``.
            response_format: Output format specification.
            stop: Up to 4 stop sequences.
            seed: Integer seed for deterministic sampling.
            reasoning_effort: Reasoning effort: ``"xhigh"``, ``"high"``,
                              ``"medium"``, ``"low"``, ``"minimal"``, ``"none"``.
            reasoning_max_tokens: Max reasoning token budget (min 1024).
            verbosity: Output verbosity: ``"low"``, ``"medium"``, ``"high"``.
            parallel_tool_calls: Whether to allow parallel tool calls.
            previous_response_id: ID of a previous response to continue from.
            logprobs: Whether to return log probabilities.
            top_logprobs: Number of most-likely tokens at each position ``[0, 20]``.
            logit_bias: Token ID to bias value mapping.
            tools: List of tool definitions. Pass a
                   :class:`~octen.models.chat.OctenSearchTool` to enable web
                   search, an :class:`~octen.models.chat.OctenBroadSearchTool`
                   to enable broad (multi-query) web search, and/or
                   :class:`~octen.models.chat.Tool` function tools. Dicts are
                   accepted and dispatched by ``type``.
            tool_choice: Tool selection strategy: ``"none"``, ``"auto"``,
                         ``"required"``, or a dict specifying a particular tool.
            user: Opaque end-user identifier.
            timeout: Per-request timeout in seconds; overrides the client default.
                     Defaults to ``DEFAULT_CHAT_TIMEOUT`` (60s) if not set.

        Returns:
            :class:`~octen.models.chat.ChatCompletion` when ``stream=False``,
            or a :class:`~octen.core.streaming.Stream` when ``stream=True``.
        """
        # Normalise messages: accept both ChatMessage and plain dicts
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

        # Build and validate request via Pydantic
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

        # per-call > whatever the client was constructed with (the chat default
        # when the caller set nothing)
        effective_timeout = timeout if timeout is not None else self._default_timeout

        if stream:
            return self._client.stream_request(
                method="POST",
                endpoint=ENDPOINT_CHAT,
                json=payload,
                timeout=effective_timeout,
            )

        response_data = self._client.request(
            method="POST",
            endpoint=ENDPOINT_CHAT,
            json=payload,
            timeout=effective_timeout,
        )
        return self._parse_response(ChatCompletion, "chat", response_data)
