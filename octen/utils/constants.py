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
ENDPOINT_EMBEDDING = "/embedding"
ENDPOINT_EXTRACT = "/extract"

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

SEARCH_TYPES = {"auto", "keyword", "semantic"}

TIME_BASIS_OPTIONS = {"auto", "published", "crawled"}

FORMAT_OPTIONS = {"text", "markdown"}

SAFESEARCH_OPTIONS = {"off", "strict"}

INPUT_TYPES = {"query", "document"}

# ── Chat constants ────────────────────────────────────────────────────────────

ENDPOINT_CHAT = "/v1/chat/completions"

DEFAULT_CHAT_TIMEOUT = 60.0

HEADER_AUTHORIZATION = "Authorization"

REASONING_EFFORTS = {"low", "medium", "high"}
RESPONSE_FORMAT_TYPES = {"text", "json_object", "json_schema"}
WEB_SEARCH_OPTIONS = {"on", "off"}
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
