"""Octen SDK data models"""

from .base import OctenBaseModel
from .search import (
    HighlightOptions,
    FullContentOptions,
    SearchRequest,
    SearchResult,
    SearchResponse,
)
from .embedding import (
    EmbeddingRequest,
    EmbeddingObject,
    EmbeddingResponse,
)
from .vl_embedding import (
    VLEmbeddingContent,
    VLEmbeddingInput,
    VLEmbeddingRequest,
    VLEmbeddingResult,
    VLEmbeddingUsage,
    VLEmbeddingResponse,
)
from .chat import (
    ChatMessage,
    WebSearchOptions,
    ResponseFormat,
    JSONSchema,
    Tool,
    ToolFunction,
    Reasoning,
    ChatRequest,
    ChatCompletion,
    ChatSearchResult,
    Usage,
    Choice,
    AssistantMessage,
    ToolCallItem,
    ToolCallFunction,
    SearchItem,
    StreamEvent,
    StreamChoice,
    StreamDelta,
    StreamError,
)
from .extract import (
    ExtractRequest,
    ExtractResponse,
    ExtractItem,
    ExtractCategory,
    ExtractPageStructure,
)

__all__ = [
    "OctenBaseModel",
    # Search models
    "HighlightOptions",
    "FullContentOptions",
    "SearchRequest",
    "SearchResult",
    "SearchResponse",
    # Embedding models
    "EmbeddingRequest",
    "EmbeddingObject",
    "EmbeddingResponse",
    # VL embedding models
    "VLEmbeddingContent",
    "VLEmbeddingInput",
    "VLEmbeddingRequest",
    "VLEmbeddingResult",
    "VLEmbeddingUsage",
    "VLEmbeddingResponse",
    # Chat models
    "ChatMessage",
    "WebSearchOptions",
    "ResponseFormat",
    "JSONSchema",
    "Tool",
    "ToolFunction",
    "Reasoning",
    "ChatRequest",
    "ChatCompletion",
    "ChatSearchResult",
    "Usage",
    "Choice",
    "AssistantMessage",
    "ToolCallItem",
    "ToolCallFunction",
    "SearchItem",
    "StreamEvent",
    "StreamChoice",
    "StreamDelta",
    "StreamError",
    # Extract models
    "ExtractRequest",
    "ExtractResponse",
    "ExtractItem",
    "ExtractCategory",
    "ExtractPageStructure",
]
