"""Octen SDK data models"""

from .base import OctenBaseModel
from .search import (
    HighlightOptions,
    FullContentOptions,
    SearchOptions,
    SearchRequest,
    SearchResult,
    SearchResponse,
    BroadSearchRequest,
    BroadSearchResponse,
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
from .image_search import (
    HtmlSnippetOptions,
    ImageSearchInput,
    ImageSearchRequest,
    ImageSearchResponse,
)
from .video_search import (
    VideoSearchInput,
    VideoMatchSegment,
    VideoSearchRequest,
    VideoSearchResponse,
)

__all__ = [
    "OctenBaseModel",
    # Search models
    "HighlightOptions",
    "FullContentOptions",
    "SearchOptions",
    "SearchRequest",
    "SearchResult",
    "SearchResponse",
    "BroadSearchRequest",
    "BroadSearchResponse",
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
    # Image search models (invite-only beta)
    "HtmlSnippetOptions",
    "ImageSearchInput",
    "ImageSearchRequest",
    "ImageSearchResponse",
    # Video search models (invite-only beta)
    "VideoSearchInput",
    "VideoMatchSegment",
    "VideoSearchRequest",
    "VideoSearchResponse",
]
