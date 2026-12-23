"""Unit tests for the Chat resource and models"""

import json
import pytest
from unittest.mock import MagicMock, patch
from pydantic import ValidationError

from octen import Octen
from octen.models import (
    ChatMessage,
    ChatContentBlock,
    CacheControl,
    ResponseFormat,
    Tool,
    ToolFunction,
    WebSearchOptions,
    OctenSearchTool,
    OctenSearchToolParameters,
    OctenBroadSearchTool,
    OctenBroadSearchToolParameters,
    Reasoning,
    ChatCompletion,
    StreamEvent,
    Usage,
)
from octen.core.exceptions import (
    OctenAuthenticationError,
    OctenRateLimitError,
    OctenAPIError,
    OctenStreamError,
    OctenValidationError,
)


# -- Fixtures ------------------------------------------------------------------

@pytest.fixture
def client():
    """Create a client with a dummy API key."""
    return Octen(api_key="octen-test-key")


@pytest.fixture
def mock_http_client():
    """Create a mock HTTPClient."""
    return MagicMock()


@pytest.fixture
def sample_completion_response():
    """A minimal valid non-streaming response payload."""
    return {
        "id": "chatcmpl-abc123",
        "model": "openai/gpt-5.4",
        "created": 1710000000,
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": "Hello! How can I help you today?",
                },
            }
        ],
        "meta": {
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 8,
                "total_tokens": 18,
                "num_search_queries": 0,
            }
        },
    }


@pytest.fixture
def sample_reasoning_response():
    """A response exercising reasoning, reasoning_details, annotations, and usage details."""
    return {
        "request_id": "req-reason-1",
        "model": "google/gemini-3.1-flash-lite",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "logprobs": None,
                "message": {
                    "role": "assistant",
                    "content": "The capital of France is Paris.",
                    "reasoning": "The user asks about France's capital; that's Paris.",
                    "reasoning_details": [
                        {
                            "format": "text",
                            "index": 0,
                            "type": "reasoning.text",
                            "text": "Recall France facts.",
                        },
                        {
                            "format": "text",
                            "index": 1,
                            "type": "reasoning.summary",
                            "summary": "Answer: Paris.",
                        },
                    ],
                    "annotations": [
                        {
                            "type": "url_citation",
                            "url_citation": {
                                "url": "https://example.com/paris",
                                "title": "Paris",
                                "start_index": 0,
                                "end_index": 5,
                            },
                        }
                    ],
                },
            }
        ],
        "meta": {
            "usage": {
                "prompt_tokens": 12,
                "completion_tokens": 20,
                "total_tokens": 32,
                "num_search_queries": 1,
                "full_content_tokens": 100,
                "prompt_tokens_details": {"cached_tokens": 8, "cache_write_tokens": 4},
                "completion_tokens_details": {"reasoning_tokens": 6},
            }
        },
        "warning": None,
    }


@pytest.fixture
def sample_search_response():
    """A response payload that includes search results."""
    return {
        "id": "chatcmpl-search123",
        "model": "openai/gpt-5.4",
        "created": 1710000001,
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": "Here are today's highlights..."},
            }
        ],
        "search_results": [
            {
                "query": "tech news today",
                "results": [
                    {
                        "title": "AI breakthrough announced",
                        "url": "https://example.com/news/1",
                        "highlight": "Researchers announced a major AI breakthrough...",
                    },
                    {
                        "title": "New Python release",
                        "url": "https://example.com/news/2",
                        "highlight": "Python 3.14 released with new features...",
                    },
                ],
            }
        ],
        "meta": {
            "usage": {
                "prompt_tokens": 200,
                "completion_tokens": 50,
                "total_tokens": 250,
                "num_search_queries": 1,
                "full_content_tokens": 0,
            }
        },
        "citations": "1,2",
    }


# -- Model validation tests ----------------------------------------------------

class TestChatMessage:
    def test_valid_user_message(self):
        msg = ChatMessage(role="user", content="Hello")
        assert msg.role == "user"
        assert msg.content == "Hello"

    def test_valid_system_message(self):
        msg = ChatMessage(role="system", content="You are helpful")
        assert msg.role == "system"

    def test_multimodal_content(self):
        content = [
            {"type": "text", "text": "Describe this image"},
            {"type": "image_url", "image_url": {"url": "https://example.com/img.png"}},
        ]
        msg = ChatMessage(role="user", content=content)
        assert isinstance(msg.content, list)

    def test_tool_message(self):
        msg = ChatMessage(role="tool", content='{"result": "ok"}', tool_call_id="call_abc")
        assert msg.tool_call_id == "call_abc"

    def test_content_block_with_cache_control(self):
        msg = ChatMessage(
            role="user",
            content=[
                ChatContentBlock(
                    type="text",
                    text="Summarise the attached doc.",
                    cache_control=CacheControl(type="ephemeral", ttl="1h"),
                )
            ],
        )
        assert isinstance(msg.content, list)
        assert msg.content[0].cache_control.ttl == "1h"
        assert msg.content[0].cache_control.type == "ephemeral"

    def test_content_block_dict_coerced(self):
        msg = ChatMessage(
            role="user",
            content=[
                {"type": "text", "text": "hi", "cache_control": {"type": "ephemeral"}},
            ],
        )
        assert msg.content[0].cache_control.ttl == "5m"  # default


class TestCacheControl:
    def test_defaults(self):
        cc = CacheControl()
        assert cc.type == "ephemeral"
        assert cc.ttl == "5m"

    def test_invalid_ttl(self):
        with pytest.raises(ValidationError):
            CacheControl(ttl="2h")

    def test_invalid_type(self):
        with pytest.raises(ValidationError):
            CacheControl(type="persistent")


class TestOctenSearchTool:
    def test_defaults(self):
        tool = OctenSearchTool()
        assert tool.type == "octen_search"
        assert tool.parameters is None

    def test_full_parameters(self):
        params = OctenSearchToolParameters(
            max_searches=3,
            count=10,
            include_domains=["example.com"],
            time_basis="published",
            format="markdown",
            safesearch="strict",
        )
        tool = OctenSearchTool(parameters=params)
        assert tool.parameters.max_searches == 3
        assert tool.parameters.count == 10
        assert tool.parameters.format == "markdown"

    def test_invalid_time_basis(self):
        with pytest.raises(ValidationError):
            OctenSearchToolParameters(time_basis="modified")

    def test_invalid_format(self):
        with pytest.raises(ValidationError):
            OctenSearchToolParameters(format="html")

    def test_invalid_safesearch(self):
        with pytest.raises(ValidationError):
            OctenSearchToolParameters(safesearch="medium")

    def test_too_many_include_text(self):
        with pytest.raises(ValidationError):
            OctenSearchToolParameters(include_text=["a", "b", "c", "d", "e", "f"])

    def test_reuses_search_highlight_full_content(self):
        from octen.models.search import HighlightOptions, FullContentOptions
        params = OctenSearchToolParameters(
            highlight=HighlightOptions(enable=True, max_tokens=600),
            full_content=FullContentOptions(enable=True, max_tokens=4096),
        )
        assert params.highlight.max_tokens == 600
        assert params.full_content.max_tokens == 4096

    def test_web_search_options_fields(self):
        """time_range / include_images (WebSearchOptions parity)."""
        params = OctenSearchToolParameters(
            time_range="week",
            include_images=True,
        )
        assert params.time_range == "week"
        assert params.include_images is True

    def test_language_param_accepted(self):
        """language (list of ISO 639-1 codes) is accepted on the search tool params."""
        params = OctenSearchToolParameters(language=["ja"])
        assert params.language == ["ja"]
        # Defaults to None (omitted) when unset
        assert OctenSearchToolParameters().language is None

    def test_web_search_options_default_to_none(self):
        """New fields default to None (omitted from the body → server defaults)."""
        params = OctenSearchToolParameters()
        assert params.time_range is None
        assert params.include_images is None

    def test_topic_is_not_a_declared_option(self):
        # Not in the public API reference.
        assert "topic" not in WebSearchOptions.model_fields

    @pytest.mark.parametrize("params_cls", [OctenSearchToolParameters, OctenBroadSearchToolParameters])
    def test_removed_topic_is_refused_not_passed_through(self, params_cls):
        with pytest.raises(ValidationError, match="topic"):
            params_cls(topic="news")

    @pytest.mark.parametrize("params_cls", [OctenSearchToolParameters, OctenBroadSearchToolParameters])
    def test_removed_topic_is_refused_in_any_mapping(self, params_cls):
        from collections import UserDict

        with pytest.raises(ValidationError, match="topic"):
            params_cls.model_validate(UserDict(topic="news"))
        kept = params_cls.model_validate(UserDict(future_option=1))
        assert kept.model_dump()["future_option"] == 1

    def test_invalid_time_range(self):
        with pytest.raises(ValidationError):
            OctenSearchToolParameters(time_range="decade")

    def test_invalid_tool_type_rejected(self):
        with pytest.raises(ValidationError):
            OctenSearchTool(type="octen_broad_search")

    def test_parameters_subclass_shared_options(self):
        assert issubclass(OctenSearchToolParameters, WebSearchOptions)


class TestOctenBroadSearchTool:
    def test_defaults(self):
        tool = OctenBroadSearchTool()
        assert tool.type == "octen_broad_search"
        assert tool.parameters is None

    def test_full_parameters(self):
        params = OctenBroadSearchToolParameters(
            max_queries=3,
            count=10,
            time_range="month",
            include_domains=["example.com"],
            format="markdown",
        )
        tool = OctenBroadSearchTool(parameters=params)
        assert tool.parameters.max_queries == 3
        assert tool.parameters.time_range == "month"

    def test_max_queries_unset_by_default(self):
        params = OctenBroadSearchToolParameters()
        assert params.max_queries is None
        assert params.to_dict() == {}

    def test_max_queries_bounds(self):
        with pytest.raises(ValidationError):
            OctenBroadSearchToolParameters(max_queries=0)
        with pytest.raises(ValidationError):
            OctenBroadSearchToolParameters(max_queries=31)

    def test_shares_web_search_options(self):
        """Both server tools compose the same WebSearchOptions base."""
        assert issubclass(OctenBroadSearchToolParameters, WebSearchOptions)

    def test_invalid_tool_type_rejected(self):
        with pytest.raises(ValidationError):
            OctenBroadSearchTool(type="octen_search")

    def test_chat_request_tools_union_accepts_broad_search(self):
        """ChatTool union: model instance and dict both resolve correctly."""
        from octen.models.chat import ChatRequest
        request = ChatRequest(
            model="openai/gpt-5.4",
            messages=[ChatMessage(role="user", content="hi")],
            tools=[
                OctenBroadSearchTool(
                    parameters=OctenBroadSearchToolParameters(max_queries=2)
                ),
                {"type": "octen_broad_search", "parameters": {"max_queries": 4}},
                {"type": "octen_search", "parameters": {"max_searches": 1}},
            ],
        )
        assert isinstance(request.tools[0], OctenBroadSearchTool)
        assert isinstance(request.tools[1], OctenBroadSearchTool)
        assert request.tools[1].parameters.max_queries == 4
        assert isinstance(request.tools[2], OctenSearchTool)


class TestReasoning:
    def test_expanded_effort_values(self):
        for effort in ("xhigh", "high", "medium", "low", "minimal", "none"):
            r = Reasoning(effort=effort)
            assert r.effort == effort

    def test_invalid_effort(self):
        with pytest.raises(ValidationError):
            Reasoning(effort="ultra")

    def test_max_tokens(self):
        r = Reasoning(effort="high", max_tokens=2048)
        assert r.max_tokens == 2048

    def test_max_tokens_below_min_rejected(self):
        with pytest.raises(ValidationError):
            Reasoning(max_tokens=512)


class TestResponseFormat:
    def test_text_format(self):
        fmt = ResponseFormat(type="text")
        assert fmt.type == "text"

    def test_json_object_format(self):
        fmt = ResponseFormat(type="json_object")
        assert fmt.type == "json_object"

    def test_invalid_type(self):
        with pytest.raises(ValidationError):
            ResponseFormat(type="xml")


class TestChatCompletion:
    def test_parse_basic(self, sample_completion_response):
        completion = ChatCompletion(**sample_completion_response)
        assert completion.id == "chatcmpl-abc123"
        assert completion.model == "openai/gpt-5.4"
        assert len(completion.choices) == 1
        assert completion.choices[0].message.content == "Hello! How can I help you today?"

    def test_text_property(self, sample_completion_response):
        completion = ChatCompletion(**sample_completion_response)
        assert completion.text == "Hello! How can I help you today?"

    def test_usage_property(self, sample_completion_response):
        completion = ChatCompletion(**sample_completion_response)
        assert completion.usage is not None
        assert completion.usage.total_tokens == 18
        assert completion.usage.prompt_tokens == 10
        assert completion.usage.completion_tokens == 8

    def test_reasoning_parsed(self, sample_reasoning_response):
        completion = ChatCompletion(**sample_reasoning_response)
        msg = completion.choices[0].message
        assert msg.reasoning == "The user asks about France's capital; that's Paris."
        assert completion.reasoning == "The user asks about France's capital; that's Paris."

    def test_reasoning_details_parsed(self, sample_reasoning_response):
        completion = ChatCompletion(**sample_reasoning_response)
        details = completion.choices[0].message.reasoning_details
        assert details is not None
        assert len(details) == 2
        assert details[0].type == "reasoning.text"
        assert details[0].text == "Recall France facts."
        assert details[1].type == "reasoning.summary"
        assert details[1].summary == "Answer: Paris."

    def test_annotations_parsed(self, sample_reasoning_response):
        completion = ChatCompletion(**sample_reasoning_response)
        annotations = completion.choices[0].message.annotations
        assert annotations is not None
        assert annotations[0].type == "url_citation"
        assert annotations[0].url_citation.url == "https://example.com/paris"
        assert annotations[0].url_citation.start_index == 0
        assert annotations[0].url_citation.end_index == 5

    def test_usage_details_parsed(self, sample_reasoning_response):
        completion = ChatCompletion(**sample_reasoning_response)
        usage = completion.usage
        assert usage.full_content_tokens == 100
        assert usage.prompt_tokens_details.cached_tokens == 8
        assert usage.prompt_tokens_details.cache_write_tokens == 4
        assert usage.completion_tokens_details.reasoning_tokens == 6

    def test_reasoning_falls_back_to_reasoning_content(self):
        """Legacy server shape: reasoning_content is kept (extra=allow) and surfaced."""
        response = {
            "request_id": "req-legacy",
            "model": "openai/gpt-5.4",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "ok",
                        "reasoning_content": "legacy chain-of-thought",
                    },
                }
            ],
        }
        completion = ChatCompletion(**response)
        assert completion.reasoning == "legacy chain-of-thought"

    def test_search_results(self, sample_search_response):
        completion = ChatCompletion(**sample_search_response)
        assert completion.search_results is not None
        assert len(completion.search_results) == 1
        assert completion.search_results[0].query == "tech news today"
        assert len(completion.search_results[0].results) == 2
        assert completion.citations == "1,2"

    def test_no_usage_when_meta_missing(self):
        response = {
            "id": "x",
            "model": "openai/gpt-5.4",
            "created": 1234,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "hi"}}],
        }
        completion = ChatCompletion(**response)
        assert completion.usage is None

    def test_request_id_fills_id_when_absent(self):
        """Live server returns request_id without id; SDK mirrors it into id."""
        response = {
            "request_id": "req-abc-123",
            "model": "openai/gpt-5.4",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
        }
        completion = ChatCompletion(**response)
        assert completion.id == "req-abc-123"
        assert completion.request_id == "req-abc-123"

    def test_id_fills_request_id_when_absent(self):
        """Legacy OpenAI-style fixture: id present, request_id absent."""
        response = {
            "id": "chatcmpl-xyz",
            "model": "openai/gpt-5.4",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
        }
        completion = ChatCompletion(**response)
        assert completion.id == "chatcmpl-xyz"
        assert completion.request_id == "chatcmpl-xyz"

    def test_both_id_and_request_id_preserved(self):
        """If server returns both, neither is overwritten."""
        response = {
            "id": "id-1",
            "request_id": "req-1",
            "model": "openai/gpt-5.4",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
        }
        completion = ChatCompletion(**response)
        assert completion.id == "id-1"
        assert completion.request_id == "req-1"

    def test_created_optional(self):
        """Live server may omit `created`; SDK must not require it."""
        response = {
            "request_id": "r1",
            "model": "openai/gpt-5.4",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
        }
        completion = ChatCompletion(**response)
        assert completion.created is None

    def test_both_id_and_request_id_missing_raises(self):
        """Both correlation ids missing is almost always a server regression — fail loud."""
        response = {
            "model": "openai/gpt-5.4",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
        }
        with pytest.raises(ValidationError, match="requires `id` or `request_id`"):
            ChatCompletion(**response)

    def test_empty_string_id_preserved_not_bridged(self):
        """Document current behavior: empty-string id is truthy enough to skip mirroring."""
        # `data.get("id") is None` returns False for "", so the bridge doesn't overwrite.
        response = {
            "id": "",
            "request_id": "req-1",
            "model": "openai/gpt-5.4",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
        }
        completion = ChatCompletion(**response)
        assert completion.id == ""
        assert completion.request_id == "req-1"

    def test_usage_drift_raises(self):
        """Malformed meta.usage surfaces as OctenAPIError with request_id."""
        from octen.core.exceptions import OctenAPIError
        completion = ChatCompletion(
            request_id="rid-x",
            model="openai/gpt-5.4",
            choices=[{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
            meta={"usage": "not-a-dict"},
        )
        with pytest.raises(OctenAPIError) as ei:
            _ = completion.usage
        assert ei.value.request_id == "rid-x"


class TestStreamEvent:
    def test_content_event(self):
        event = StreamEvent(**{
            "type": "content",
            "id": "evt1",
            "choices": [{"index": 0, "delta": {"content": "Hello"}, "finish_reason": None}],
        })
        assert event.type == "content"
        assert event.choices[0].delta.content == "Hello"

    def test_content_event_carries_reasoning(self):
        event = StreamEvent(**{
            "type": "content",
            "id": "evt2",
            "choices": [{"index": 0, "delta": {"reasoning": "thinking..."}, "finish_reason": None}],
        })
        assert event.choices[0].delta.reasoning == "thinking..."

    def test_search_done_event(self):
        event = StreamEvent(**{
            "type": "search_done",
            "search_results": [{"query": "test", "results": []}],
            "citations": "1",
        })
        assert event.type == "search_done"
        assert event.citations == "1"

    def test_usage_event(self):
        event = StreamEvent(**{
            "type": "usage",
            "meta": {"usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}},
        })
        assert event.usage is not None
        assert event.usage.total_tokens == 150

    def test_error_event(self):
        event = StreamEvent(**{
            "type": "error",
            "error": {"message": "unsupported model: foo/bar", "code": 400},
        })
        assert event.type == "error"
        assert event.error.code == 400
        assert "unsupported model" in event.error.message


# -- Client initialisation tests -----------------------------------------------

class TestClientInit:
    def test_empty_api_key_raises(self, monkeypatch):
        monkeypatch.delenv("OCTEN_API_KEY", raising=False)
        with pytest.raises(OctenAuthenticationError, match="No API key provided"):
            Octen(api_key="")

    def test_repr(self, client):
        assert "Octen" in repr(client)

    def test_context_manager(self):
        with Octen(api_key="octen-test-key") as c:
            assert c is not None

    def test_chat_resource_accessible(self, client):
        assert hasattr(client, "chat")
        from octen.resources.chat import ChatResource
        assert isinstance(client.chat, ChatResource)


# -- Chat resource integration tests -------------------------------------------

class TestChatCreate:
    def test_non_streaming_success(self, mock_http_client, sample_completion_response):
        mock_http_client.request.return_value = sample_completion_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            response = client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
            )

        assert isinstance(response, ChatCompletion)
        assert response.text == "Hello! How can I help you today?"
        mock_http_client.request.assert_called_once()

    def test_streaming_returns_stream(self, mock_http_client):
        from octen.core.streaming import Stream
        mock_stream = MagicMock(spec=Stream)
        mock_http_client.stream_request.return_value = mock_stream

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            result = client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                stream=True,
            )

        assert result is mock_stream
        mock_http_client.stream_request.assert_called_once()

    def test_dict_messages_accepted(self, mock_http_client, sample_completion_response):
        mock_http_client.request.return_value = sample_completion_response

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            response = client.chat.create(
                model="openai/gpt-5.4",
                messages=[{"role": "user", "content": "Hello"}],
            )
        assert isinstance(response, ChatCompletion)

    def test_payload_includes_octen_search_tool(self, mock_http_client, sample_completion_response):
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[OctenSearchTool(parameters=OctenSearchToolParameters(count=5))],
                temperature=0.7,
            )

        payload = captured.get("json", {})
        assert "web_search" not in payload
        assert payload.get("temperature") == 0.7
        tools = payload.get("tools")
        assert tools and tools[0]["type"] == "octen_search"
        assert tools[0]["parameters"]["count"] == 5

    def test_octen_search_tool_as_dict(self, mock_http_client, sample_completion_response):
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[{"type": "octen_search", "parameters": {"max_searches": 2}}],
            )

        tools = captured.get("json", {}).get("tools")
        assert tools[0]["type"] == "octen_search"
        assert tools[0]["parameters"]["max_searches"] == 2

    def test_web_search_options_serialized_when_set(self, mock_http_client, sample_completion_response):
        """time_range/include_images land in the wire payload when set."""
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[OctenSearchTool(parameters=OctenSearchToolParameters(
                    time_range="week",
                    include_images=True,
                ))],
            )

        params = captured.get("json", {})["tools"][0]["parameters"]
        assert params["time_range"] == "week"
        assert params["include_images"] is True

    def test_web_search_options_omitted_when_unset(self, mock_http_client, sample_completion_response):
        """Unset options are excluded from the body so server defaults apply."""
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[OctenSearchTool(parameters=OctenSearchToolParameters(count=3))],
            )

        params = captured.get("json", {})["tools"][0]["parameters"]
        assert params["count"] == 3
        for absent in ("topic", "time_range", "include_images"):
            assert absent not in params

    def test_language_serialized_on_search_tool(self, mock_http_client, sample_completion_response):
        """language lands in the octen_search tool parameters when set."""
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[OctenSearchTool(parameters=OctenSearchToolParameters(
                    language=["ja"], count=2,
                ))],
            )

        params = captured.get("json", {})["tools"][0]["parameters"]
        assert params["language"] == ["ja"]
        assert params["count"] == 2

    def test_language_omitted_on_search_tool_when_unset(self, mock_http_client, sample_completion_response):
        """Unset language is excluded from the tool parameters."""
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[OctenSearchTool(parameters=OctenSearchToolParameters(count=3))],
            )

        params = captured.get("json", {})["tools"][0]["parameters"]
        assert "language" not in params

    def test_payload_includes_octen_broad_search_tool(self, mock_http_client, sample_completion_response):
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[OctenBroadSearchTool(parameters=OctenBroadSearchToolParameters(
                    max_queries=2, count=2,
                ))],
            )

        tools = captured.get("json", {}).get("tools")
        assert tools and tools[0]["type"] == "octen_broad_search"
        assert tools[0]["parameters"]["max_queries"] == 2
        assert tools[0]["parameters"]["count"] == 2
        assert "max_searches" not in tools[0]["parameters"]

    def test_octen_broad_search_tool_as_dict(self, mock_http_client, sample_completion_response):
        """Plain-dict broad-search tool is dispatched by type."""
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                tools=[{"type": "octen_broad_search", "parameters": {"max_queries": 3}}],
            )

        tools = captured.get("json", {}).get("tools")
        assert tools[0]["type"] == "octen_broad_search"
        assert tools[0]["parameters"]["max_queries"] == 3

    def test_new_sampling_params_serialized(self, mock_http_client, sample_completion_response):
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                top_k=40,
                min_p=0.05,
                top_a=0.2,
                repetition_penalty=1.1,
                verbosity="high",
                parallel_tool_calls=False,
                previous_response_id="resp-prev-1",
            )

        payload = captured.get("json", {})
        assert payload["top_k"] == 40
        assert payload["min_p"] == 0.05
        assert payload["top_a"] == 0.2
        assert payload["repetition_penalty"] == 1.1
        assert payload["verbosity"] == "high"
        assert payload["parallel_tool_calls"] is False
        assert payload["previous_response_id"] == "resp-prev-1"

    def test_reasoning_effort_and_max_tokens_serialized(self, mock_http_client, sample_completion_response):
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
                reasoning_effort="xhigh",
                reasoning_max_tokens=2048,
            )

        reasoning = captured.get("json", {}).get("reasoning")
        assert reasoning == {"effort": "xhigh", "max_tokens": 2048}

    def test_invalid_verbosity_rejected(self, mock_http_client, sample_completion_response):
        mock_http_client.request.return_value = sample_completion_response
        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client
            with pytest.raises(OctenValidationError):
                client.chat.create(
                    model="openai/gpt-5.4",
                    messages=[ChatMessage(role="user", content="Hello")],
                    verbosity="loud",
                )

    def test_cache_control_in_message_payload(self, mock_http_client, sample_completion_response):
        captured = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured.update({"json": json}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[
                    ChatMessage(
                        role="user",
                        content=[
                            ChatContentBlock(
                                type="text",
                                text="Cached prefix",
                                cache_control=CacheControl(ttl="1h"),
                            )
                        ],
                    )
                ],
            )

        block = captured.get("json", {})["messages"][0]["content"][0]
        assert block["type"] == "text"
        assert block["cache_control"] == {"type": "ephemeral", "ttl": "1h"}

    def test_none_params_excluded_from_payload(self, mock_http_client, sample_completion_response):
        captured_payload = {}

        mock_http_client.request.side_effect = lambda method, endpoint, json=None, **kw: (
            captured_payload.update(json or {}) or sample_completion_response
        )

        with Octen(api_key="octen-test-key") as client:
            client._http_client = mock_http_client
            client.chat._client = mock_http_client

            client.chat.create(
                model="openai/gpt-5.4",
                messages=[ChatMessage(role="user", content="Hello")],
            )

        assert "temperature" not in captured_payload
        assert "top_p" not in captured_payload
        assert "max_tokens" not in captured_payload


# -- OctenStreamError tests ----------------------------------------------------

class TestOctenStreamError:
    def test_stream_error_attributes(self):
        err = OctenStreamError(message="model not found", code=404)
        assert err.message == "model not found"
        assert err.code == 404
        assert "model not found" in str(err)
        assert "404" in str(err)


# -- pytest-asyncio tests ------------------------------------------------------

@pytest.mark.asyncio
async def test_async_client_init():
    from octen import AsyncOcten
    async with AsyncOcten(api_key="octen-test-key") as client:
        assert client is not None
        assert hasattr(client, "chat")
        assert "AsyncOcten" in repr(client)


def test_json_schema_serializes_schema_key():
    """Regression: response_format.json_schema must emit `schema`, not `schema_`.
    Caught via live e2e — the API 400s ("Missing required parameter
    response_format.json_schema.schema") when the pydantic field name leaks.
    """
    from octen.models.chat import JSONSchema
    dumped = JSONSchema(name="w", strict=True, schema={"type": "object"}).model_dump(exclude_none=True)
    assert "schema" in dumped and "schema_" not in dumped
    assert dumped["schema"] == {"type": "object"}


# API reference 2026-12-23: ChatJsonSchemaSpec.strict defaults to true.
@pytest.mark.parametrize("fields, expected", [({}, True), ({"strict": True}, True), ({"strict": False}, False)])
@pytest.mark.parametrize("as_dict", [False, True], ids=["model", "dict"])
def test_json_schema_strict_defaults_to_true(fields, expected, as_dict):
    from octen.models.chat import ChatRequest, JSONSchema, ResponseFormat

    spec = {"name": "w", "schema": {"type": "object"}, **fields}
    response_format = {"type": "json_schema", "json_schema": spec}
    if not as_dict:
        response_format = ResponseFormat(type="json_schema", json_schema=JSONSchema(**spec))
    req = ChatRequest(
        model="m", messages=[{"role": "user", "content": "q"}], response_format=response_format
    )
    assert req.response_format.json_schema.strict is expected
    assert req.to_dict()["response_format"]["json_schema"] == {**spec, "strict": expected}


class TestChatWireIntent:
    """`tools=[]` is a decision; omitting tools is not the same thing."""

    @staticmethod
    def _pair():
        from unittest.mock import MagicMock
        from octen.core.http_client import HTTPClient

        http = MagicMock(spec=HTTPClient)
        http.request.return_value = {
            "id": "c1",
            "object": "chat.completion",
            "created": 1,
            "model": "m",
            "choices": [
                {"index": 0, "message": {"role": "assistant", "content": "hi"}, "finish_reason": "stop"}
            ],
        }
        client = Octen(api_key="octen-test-key")
        client._http_client = http
        client.chat._client = http
        return client, http

    MESSAGES = [{"role": "user", "content": "hi"}]

    def test_an_explicit_empty_tools_list_is_sent(self):
        client, http = self._pair()
        client.chat.create(messages=self.MESSAGES, model="m", tools=[])
        assert http.request.call_args.kwargs["json"]["tools"] == []

    def test_omitting_tools_omits_the_field(self):
        client, http = self._pair()
        client.chat.create(messages=self.MESSAGES, model="m")
        assert "tools" not in http.request.call_args.kwargs["json"]

    def test_explicit_false_flags_are_preserved(self):
        client, http = self._pair()
        client.chat.create(messages=self.MESSAGES, model="m", parallel_tool_calls=False)
        assert http.request.call_args.kwargs["json"]["parallel_tool_calls"] is False

    @pytest.mark.parametrize("kind", ["octen_search", "octen_broad_search"])
    def test_removed_tool_topic_is_refused_before_sending(self, kind):
        client, http = self._pair()
        tool = {"type": kind, "parameters": {"topic": "news"}}
        with pytest.raises((ValidationError, OctenValidationError), match="topic"):
            client.chat.create(messages=self.MESSAGES, model="m", tools=[tool])
        http.request.assert_not_called()

    def test_other_tool_extras_still_reach_the_wire(self):
        client, http = self._pair()
        tools = [
            {"type": "octen_search", "parameters": {"future_option": 1}},
            OctenBroadSearchTool(parameters=OctenBroadSearchToolParameters(future_option=2)),
        ]
        client.chat.create(messages=self.MESSAGES, model="m", tools=tools)
        sent = http.request.call_args.kwargs["json"]["tools"]
        assert [t["parameters"]["future_option"] for t in sent] == [1, 2]

    def test_no_json_null_reaches_the_wire(self):
        client, http = self._pair()
        client.chat.create(messages=self.MESSAGES, model="m", temperature=0.0)
        payload = http.request.call_args.kwargs["json"]
        assert None not in payload.values()
        assert payload["temperature"] == 0.0
