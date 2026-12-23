"""Octen Python SDK

A Python SDK for accessing the Octen API, providing search, embedding,
LLM chat, and URL extraction capabilities.

Basic usage::

    from octen import Octen

    with Octen(api_key="your-api-key") as client:
        # Search
        response = client.search.search("Python", count=5)
        for result in response.results:
            print(result['title'])

        # Embedding
        embedding = client.embedding.create("Hello")
        vector = embedding.get_first_embedding()

        # Chat
        from octen import ChatMessage
        response = client.chat.create(
            model="openai/gpt-5.4",
            messages=[ChatMessage(role="user", content="Hello!")],
        )
        print(response.text)
"""

from .version import __version__, __author__, __license__
from .client import Octen
from .async_client import AsyncOcten

# Core exceptions
from .core.exceptions import (
    OctenError,
    OctenAPIError,
    OctenTimeoutError,
    OctenConnectionError,
    OctenValidationError,
    OctenRateLimitError,
    OctenAuthenticationError,
    OctenStreamError,
    OctenWebhookVerificationError,
)

# Monitor API
from ._not_given import NOT_GIVEN, NotGiven
from .models.monitor import (
    Monitor,
    MonitorCreateRequest,
    MonitorDeleteResponse,
    MonitorEmailOptions,
    MonitorEventListResponse,
    MonitorFullContentOptions,
    MonitorHighlightOptions,
    MonitorEvent,
    MonitorItem,
    MonitorListResponse,
    MonitorOutputSchemaField,
    MonitorPageOptions,
    MonitorPagePatch,
    MonitorResponse,
    MonitorRun,
    MonitorRunListResponse,
    MonitorRunResponse,
    MonitorSchedule,
    MonitorSchedulePatch,
    MonitorTopicOptions,
    MonitorTopicPatch,
    MonitorTriggerResponse,
    MonitorUpdateRequest,
    MonitorWebhookConfig,
    MonitorWebhookOptions,
    MonitorWebhookPatch,
    MonitorWebhookPayload,
)
from .webhooks import verify_webhook

# Search Agent API
from .models.search_agent import (
    SearchAgentAnnotation,
    SearchAgentAnswer,
    SearchAgentChoice,
    SearchAgentError,
    SearchAgentMessage,
    SearchAgentMeta,
    SearchAgentRequest,
    SearchAgentResponse,
    SearchAgentResponseFormat,
    SearchAgentTask,
    SearchAgentTextContentBlock,
    SearchAgentUrlCitation,
)

# Search & embedding models
from .models.search import (
    HighlightOptions,
    FullContentOptions,
    CommonSearchOptions,
    SearchOptions,
    SearchRequest,
    SearchResponse,
    SubjectsOptions,
    NewsSearchRequest,
    NewsSearchResponse,
    EntitiesOptions,
    BusinessRecordOptions,
    BusinessSearchRequest,
    BusinessSearchResponse,
    PulseSearchRequest,
    PulseSearchResponse,
    BroadSearchOptions,
    BroadSearchRequest,
    PremierSearchRequest,
    BroadSearchResponse,
)
from .models.embedding import (
    EmbeddingRequest,
    EmbeddingResponse,
)
from .models.vl_embedding import (
    VLEmbeddingContent,
    VLEmbeddingInput,
    VLEmbeddingRequest,
    VLEmbeddingResult,
    VLEmbeddingUsage,
    VLEmbeddingResponse,
)

# Chat models
from .models.chat import (
    ChatMessage,
    ChatContentBlock,
    CacheControl,
    WebSearchOptions,
    OctenSearchTool,
    OctenSearchToolParameters,
    OctenBroadSearchTool,
    OctenBroadSearchToolParameters,
    Tool,
    ToolFunction,
    ChatCompletion,
    StreamEvent,
    Usage,
)

# Extract models
from .models.extract import (
    ExtractRequest,
    ExtractResponse,
    ExtractItem,
    ExtractCategory,
    ExtractPageStructure,
    ExtractLinksOptions,
    ExtractLink,
    ExtractHTMLOptions,
    ExtractHTML,
    ExtractBrandOptions,
    ExtractBrand,
    ExtractBrandLogo,
    ExtractBrandColors,
    ExtractBrandFont,
    ExtractBrandConfidence,
)

# Image / Video search models (video search is invite-only beta)
from .models.place_search import (
    PlaceSearchRequest,
    PlaceSearchResponse,
    UserLocation,
    PlacesOptions,
    PlaceWebSearchOptions,
)
from .models.image_search import (
    ImageSearchInput,
    ImageSearchRequest,
    ImageSearchResponse,
)
from .models.design_search import (
    DesignImageOptions,
    DesignSearchRequest,
    DesignSearchResponse,
    DesignSnippetOptions,
    DesignWebSearchOptions,
)
from .models.video_search import (
    VideoSearchInput,
    VideoMatchSegment,
    VideoSearchRequest,
    VideoSearchResponse,
)

__all__ = [
    # Version info
    "__version__",
    "__author__",
    "__license__",
    # Clients
    "Octen",
    "AsyncOcten",
    # Exceptions
    "OctenError",
    "OctenAPIError",
    "OctenTimeoutError",
    "OctenConnectionError",
    "OctenValidationError",
    "OctenRateLimitError",
    "OctenAuthenticationError",
    "OctenStreamError",
    "OctenWebhookVerificationError",
    # Monitor API
    "verify_webhook",
    "MonitorWebhookPayload",
    "NOT_GIVEN",
    "NotGiven",
    "Monitor",
    "MonitorCreateRequest",
    "MonitorDeleteResponse",
    "MonitorEmailOptions",
    "MonitorEventListResponse",
    "MonitorFullContentOptions",
    "MonitorHighlightOptions",
    "MonitorEvent",
    "MonitorItem",
    "MonitorListResponse",
    "MonitorOutputSchemaField",
    "MonitorPageOptions",
    "MonitorPagePatch",
    "MonitorResponse",
    "MonitorRun",
    "MonitorRunListResponse",
    "MonitorRunResponse",
    "MonitorSchedule",
    "MonitorSchedulePatch",
    "MonitorTopicOptions",
    "MonitorTopicPatch",
    "MonitorTriggerResponse",
    "MonitorUpdateRequest",
    "MonitorWebhookConfig",
    "MonitorWebhookOptions",
    "MonitorWebhookPatch",
    # Search Agent API
    "SearchAgentAnnotation",
    "SearchAgentAnswer",
    "SearchAgentChoice",
    "SearchAgentError",
    "SearchAgentMessage",
    "SearchAgentMeta",
    "SearchAgentRequest",
    "SearchAgentResponse",
    "SearchAgentResponseFormat",
    "SearchAgentTask",
    "SearchAgentTextContentBlock",
    "SearchAgentUrlCitation",
    # Search & embedding models
    "HighlightOptions",
    "FullContentOptions",
    "SearchOptions",
    "SearchRequest",
    "SearchResponse",
    "CommonSearchOptions",
    "SubjectsOptions",
    "NewsSearchRequest",
    "NewsSearchResponse",
    "EntitiesOptions",
    "BusinessRecordOptions",
    "BusinessSearchRequest",
    "BusinessSearchResponse",
    "PulseSearchRequest",
    "PulseSearchResponse",
    "BroadSearchOptions",
    "BroadSearchRequest",
    "PremierSearchRequest",
    "BroadSearchResponse",
    "EmbeddingRequest",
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
    "ChatContentBlock",
    "CacheControl",
    "WebSearchOptions",
    "OctenSearchTool",
    "OctenSearchToolParameters",
    "OctenBroadSearchTool",
    "OctenBroadSearchToolParameters",
    "Tool",
    "ToolFunction",
    "ChatCompletion",
    "StreamEvent",
    "Usage",
    # Extract models
    "ExtractRequest",
    "ExtractResponse",
    "ExtractItem",
    "ExtractCategory",
    "ExtractPageStructure",
    "ExtractLinksOptions",
    "ExtractLink",
    "ExtractHTMLOptions",
    "ExtractHTML",
    "ExtractBrandOptions",
    "ExtractBrand",
    "ExtractBrandLogo",
    "ExtractBrandColors",
    "ExtractBrandFont",
    "ExtractBrandConfidence",
    # Image search models
    "ImageSearchInput",
    "PlaceSearchRequest",
    "PlaceSearchResponse",
    "UserLocation",
    "PlacesOptions",
    "PlaceWebSearchOptions",
    "ImageSearchRequest",
    "ImageSearchResponse",
    # Video search models (invite-only beta)
    "VideoSearchInput",
    "VideoMatchSegment",
    "VideoSearchRequest",
    "VideoSearchResponse",
    # Design search models
    "DesignImageOptions",
    "DesignSearchRequest",
    "DesignSearchResponse",
    "DesignSnippetOptions",
    "DesignWebSearchOptions",
]
