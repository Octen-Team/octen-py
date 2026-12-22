"""SDK constant definitions"""

# Default configuration
DEFAULT_BASE_URL = "https://api.octen.ai"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 3

# Connection pool configuration
DEFAULT_MAX_CONNECTIONS = 100
DEFAULT_MAX_KEEPALIVE_CONNECTIONS = 20
DEFAULT_KEEPALIVE_EXPIRY = 30.0

# Retry configuration
RETRY_BASE_DELAY = 1.0
RETRY_MAX_DELAY = 60.0

# API endpoints
ENDPOINT_SEARCH = "/search"
ENDPOINT_SEARCH_PREMIER = "/search-premier"
ENDPOINT_DESIGN_SEARCH = "/design-search"
ENDPOINT_BROAD_SEARCH = "/broad-search"
ENDPOINT_NEWS_SEARCH = "/news-search"
ENDPOINT_BUSINESS_SEARCH = "/business-search"
ENDPOINT_PLACE_SEARCH = "/place-search"
ENDPOINT_PULSE_SEARCH = "/pulse-search"
ENDPOINT_EMBEDDING = "/embedding"
ENDPOINT_VL_EMBEDDING = "/vl-embedding"
ENDPOINT_EXTRACT = "/extract"
ENDPOINT_IMAGE_SEARCH = "/image-search"
ENDPOINT_VIDEO_SEARCH = "/video-search"
ENDPOINT_MONITORS = "/monitors"

# Broad Search: upper bound on the number of sub-queries the server generates.
BROAD_SEARCH_MAX_QUERIES = 30

HEADER_API_KEY = "x-api-key"
HEADER_CONTENT_TYPE = "Content-Type"
HEADER_USER_AGENT = "User-Agent"

# User-Agent
USER_AGENT_TEMPLATE = "octen-python-sdk/{version}"

EMBEDDING_MODELS = {
    "0.6b": "octen-embedding-0.6b",
    "4b": "octen-embedding-4b",
    "8b": "octen-embedding-8b",
}

# ── VL Embedding constants ───────────────────────────────────────────────────

VL_EMBEDDING_MODELS = {
    "base": "octen-vl-embedding",
    "large": "octen-vl-embedding-large",
}

# Per-model maximum output dimension (server-enforced upper bound).
VL_EMBEDDING_MAX_DIMENSION = {
    "octen-vl-embedding": 2048,
    "octen-vl-embedding-large": 4096,
}

# Public per-request limits for the /vl-embedding contents array.
VL_EMBEDDING_MAX_CONTENTS = 20
VL_EMBEDDING_MAX_IMAGES = 5
VL_EMBEDDING_MAX_VIDEOS = 1

# Default value applied server-side when `instruct` is omitted; kept here for
# documentation only (the SDK does NOT inject it — None means "use server default").
# The same "omit-for-server-default" pattern applies to `enable_fusion` (server
# default: False) and `fps` (server default: 1) — see VLEmbeddingRequest docs.
VL_EMBEDDING_DEFAULT_INSTRUCT = "Represent the user's input."

# Result `type` values returned by /vl-embedding are enforced as a Literal on
# VLEmbeddingResult.type — see octen/models/vl_embedding.py.

TIME_BASIS_OPTIONS = {"auto", "published", "crawled"}

TIME_RANGE_OPTIONS = {"day", "week", "month", "year", "d", "w", "m", "y"}

FORMAT_OPTIONS = {"text", "markdown"}

SAFESEARCH_OPTIONS = {"off", "strict"}

PULSE_MODE_OPTIONS = {"lite", "standard"}
# result_type of Web Search, Broad Search and Web Search Premier
RESULT_TYPE_OPTIONS = {"standard", "dynamic"}

INPUT_TYPES = {"query", "document"}

# ── Chat constants ────────────────────────────────────────────────────────────

ENDPOINT_CHAT = "/v1/chat/completions"
ENDPOINT_AGENT = "/v1/agent"

DEFAULT_CHAT_TIMEOUT = 60.0

HEADER_AUTHORIZATION = "Authorization"

REASONING_EFFORTS = {"xhigh", "high", "medium", "low", "minimal", "none"}
RESPONSE_FORMAT_TYPES = {"text", "json_object", "json_schema"}
VERBOSITY_OPTIONS = {"low", "medium", "high"}
TOOL_CHOICE_KEYWORDS = {"none", "auto", "required"}

# ── Extract constants ────────────────────────────────────────────────────────

# Public batch cap enforced by the Octen API for a single /extract call.
EXTRACT_MAX_URLS = 20
EXTRACT_MAX_URL_LENGTH = 2048
EXTRACT_MAX_QUERY_LENGTH = 500
EXTRACT_MIN_TIMEOUT = 1
EXTRACT_MAX_TIMEOUT = 60
EXTRACT_DEFAULT_TIMEOUT = 30
# Server clamps max_age_seconds into [MIN, MAX]; default applies when omitted.
EXTRACT_MIN_CACHE_WINDOW_SECONDS = 300          # 5 minutes
EXTRACT_MAX_CACHE_WINDOW_SECONDS = 31_536_000   # 365 days
EXTRACT_DEFAULT_CACHE_WINDOW_SECONDS = 86_400   # 24 hours
# Extraction mode. The SDK never injects a default: omitted means the server
# uses "standard".
EXTRACT_MODE_OPTIONS = {"standard", "advanced", "auto"}
# Link collection (include_links). max_links out of range is a 400 (not
# clamped like timeout), so it is validated client-side.
EXTRACT_LINK_SCOPE_OPTIONS = {"prefer_internal", "prefer_external"}
EXTRACT_MIN_MAX_LINKS = 1
EXTRACT_MAX_MAX_LINKS = 1000
# include_html.type; {} or a null type means "raw".
EXTRACT_HTML_TYPE_OPTIONS = {"raw", "sanitized"}

# ── Place Search constants ────────────────────────────────────────────────────────────────────

# Omitted means the server uses "standard" and "relevance".
PLACES_MODE_OPTIONS = {"standard", "lite"}
PLACES_SORT_OPTIONS = {"relevance", "distance"}

# ── Image / Video search constants (video search is invite-only beta) ──────────────────────────

# Public per-request result cap enforced by the Octen API.
IMAGE_SEARCH_MAX_COUNT = 30
VIDEO_SEARCH_MAX_COUNT = 10
