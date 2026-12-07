"""Monitor API models: request bodies, responses and the webhook payload.

Limits come from the public OpenAPI spec (MonitorCreateRequest / MonitorUpdateRequest).
"""

from typing import Any, Dict, List, Literal, Optional
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic.functional_validators import AfterValidator
from typing_extensions import Annotated

from .base import OctenBaseModel, OctenRequestModel

MAX_URL_BYTES = 2048


def _host(value: str) -> str:
    # urlsplit() drops tabs and line breaks, so check the string the API will receive.
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in value):
        raise ValueError("must not contain control characters")
    try:
        parts = urlsplit(value)
        host = parts.hostname
        _ = parts.port  # raises ValueError for a non-numeric or out-of-range port
    except ValueError:
        raise ValueError("must be a valid URL") from None
    if not host or any(c.isspace() for c in host):
        raise ValueError("must include a valid host")
    return value


def _http_url(value: str) -> str:
    if not value.lower().startswith(("http://", "https://")):
        raise ValueError("must be an http or https URL")
    _host(value)
    if len(value.encode("utf-8")) > MAX_URL_BYTES:
        raise ValueError("must be at most 2048 bytes")
    return value


def _https_url(value: str) -> str:
    if not value.lower().startswith("https://"):
        raise ValueError("must be an https URL")
    _host(value)
    if len(value.encode("utf-8")) > MAX_URL_BYTES:
        raise ValueError("must be at most 2048 bytes")
    return value


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value


def _check_metadata(value: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
    if value is None:
        return value
    if len(value) > 8:
        raise ValueError("must have at most 8 pairs")
    for key, item in value.items():
        if len(key) > 16:
            raise ValueError("keys must be at most 16 characters")
        if len(item) > 512:
            raise ValueError("values must be at most 512 characters")
    return value


HttpUrl = Annotated[str, AfterValidator(_http_url)]
HttpsUrl = Annotated[str, AfterValidator(_https_url)]
Query = Annotated[str, Field(max_length=500), AfterValidator(_not_blank)]
Domain = Annotated[str, Field(max_length=60)]


# --- request bodies ----------------------------------------------------------


class MonitorOutputSchemaField(OctenRequestModel):
    """A field to extract (topic) or watch (page)."""

    field_name: str = Field(..., max_length=64)
    field_type: Literal["string", "number", "boolean"]
    field_desc: Optional[str] = Field(None, max_length=500)


class MonitorHighlightOptions(OctenRequestModel):
    enable: Optional[bool] = None
    max_tokens: Optional[int] = Field(None, ge=100, le=20000)


class MonitorFullContentOptions(OctenRequestModel):
    enable: Optional[bool] = None
    max_tokens: Optional[int] = Field(None, ge=100, le=100000)


class MonitorTopicOptions(OctenRequestModel):
    """Search settings of a topic monitor."""

    query: Query
    include_domains: Optional[List[Domain]] = Field(None, max_length=1200)
    exclude_domains: Optional[List[Domain]] = Field(None, max_length=1200)
    highlight: Optional[MonitorHighlightOptions] = None
    full_content: Optional[MonitorFullContentOptions] = None
    include_images: Optional[bool] = None
    output_schema: Optional[List[MonitorOutputSchemaField]] = Field(None, max_length=20)


class MonitorPageOptions(OctenRequestModel):
    """Settings of a page monitor."""

    urls: List[HttpUrl] = Field(..., min_length=1, max_length=10)
    output_schema: Optional[List[MonitorOutputSchemaField]] = Field(None, max_length=20)


class MonitorSchedule(OctenRequestModel):
    """How often a monitor runs: ``interval`` (such as ``"1h"``) or ``cron`` (+ ``timezone``)."""

    interval: Optional[str] = None
    cron: Optional[str] = None
    timezone: Optional[str] = None

    @model_validator(mode="after")
    def _interval_or_cron(self):
        if self.interval is not None and self.cron is not None:
            raise ValueError("schedule takes either interval or cron, not both")
        return self


class MonitorWebhookOptions(OctenRequestModel):
    url: HttpsUrl


class MonitorEmailOptions(OctenRequestModel):
    to: List[str] = Field(..., min_length=1, max_length=5)


class MonitorCreateRequest(OctenRequestModel):
    """Body of ``POST /monitors``."""

    type: Literal["topic", "page"]
    topic: Optional[MonitorTopicOptions] = None
    page: Optional[MonitorPageOptions] = None
    name: Optional[str] = Field(None, max_length=256)
    condition: Optional[str] = Field(None, max_length=1000)
    schedule: Optional[MonitorSchedule] = None
    webhook: Optional[MonitorWebhookOptions] = None
    email: Optional[MonitorEmailOptions] = None
    metadata: Optional[Dict[str, str]] = None

    @field_validator("metadata")
    @classmethod
    def _metadata_limits(cls, value: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        return _check_metadata(value)

    @model_validator(mode="after")
    def _settings_for_type(self):
        if self.type == "topic" and self.topic is None:
            raise ValueError("topic is required when type is 'topic'")
        if self.type == "page" and self.page is None:
            raise ValueError("page is required when type is 'page'")
        return self


def _not_null(value: Any) -> Any:
    if value is None:
        raise ValueError("can't be null")
    return value


class MonitorTopicPatch(OctenRequestModel):
    """Partial topic settings; send None for a sub-field to reset it to its default."""

    query: Optional[Query] = None
    include_domains: Optional[List[Domain]] = Field(None, max_length=1200)
    exclude_domains: Optional[List[Domain]] = Field(None, max_length=1200)
    highlight: Optional[MonitorHighlightOptions] = None
    full_content: Optional[MonitorFullContentOptions] = None
    include_images: Optional[bool] = None
    output_schema: Optional[List[MonitorOutputSchemaField]] = Field(None, max_length=20)

    # Runs only for a value the caller passed: a topic monitor always has a query.
    _query_not_null = field_validator("query", mode="before")(_not_null)


class MonitorPagePatch(OctenRequestModel):
    urls: Optional[List[HttpUrl]] = Field(None, min_length=1, max_length=10)
    output_schema: Optional[List[MonitorOutputSchemaField]] = Field(None, max_length=20)

    _urls_not_null = field_validator("urls", mode="before")(_not_null)


class MonitorWebhookPatch(OctenRequestModel):
    """``url`` may be left out when the monitor already has a webhook, such as to rotate the secret."""

    url: Optional[HttpsUrl] = None
    rotate_secret: Optional[bool] = None


class MonitorSchedulePatch(MonitorSchedule):
    """A replacement schedule; unlike on create, it must name ``interval`` or ``cron``."""

    @model_validator(mode="after")
    def _needs_a_mode(self):
        if not (self.interval or "").strip() and not (self.cron or "").strip():
            raise ValueError("schedule needs a non-blank interval or cron")
        return self


class MonitorUpdateRequest(OctenRequestModel):
    """Body of ``PATCH /monitors/{id}``; dumped with ``exclude_unset`` so None becomes null."""

    status: Optional[Literal["active", "paused"]] = None
    # null or "" regenerates the name from the updated settings.
    name: Optional[str] = Field(None, max_length=256)
    # Can't be changed: the current type has no effect, a different one returns 400100.
    type: Optional[str] = None
    condition: Optional[str] = Field(None, max_length=1000)
    topic: Optional[MonitorTopicPatch] = None
    page: Optional[MonitorPagePatch] = None
    schedule: Optional[MonitorSchedulePatch] = None
    webhook: Optional[MonitorWebhookPatch] = None
    email: Optional[MonitorEmailOptions] = None
    metadata: Optional[Dict[str, str]] = None

    # Leaving these out keeps them unchanged; the API refuses an explicit null.
    _not_nullable = field_validator("status", "type", "topic", "page", "schedule", mode="before")(_not_null)

    @field_validator("metadata")
    @classmethod
    def _metadata_limits(cls, value: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        return _check_metadata(value)


# --- responses ---------------------------------------------------------------


class MonitorWebhookConfig(OctenBaseModel):
    url: Optional[str] = None
    # Returned once, on create / add / rotate. Kept out of repr so logs don't leak it.
    secret: Optional[str] = Field(None, repr=False)


class Monitor(OctenBaseModel):
    """A monitor, as returned by create, get, update and list (list items carry fewer fields)."""

    monitor_id: str
    name: Optional[str] = None
    type: Optional[str] = None
    status: Optional[str] = None
    pause_reason: Optional[str] = None
    topic: Optional[Dict[str, Any]] = None
    page: Optional[Dict[str, Any]] = None
    query: Optional[str] = None
    urls: Optional[List[str]] = None
    condition: Optional[str] = None
    schedule: Optional[Dict[str, Any]] = None
    webhook: Optional[MonitorWebhookConfig] = None
    email: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
    next_run_at: Optional[str] = None
    last_notified_at: Optional[str] = None
    last_run: Optional[Dict[str, Any]] = None
    created_at: Optional[str] = None
    notifications_7d: Optional[int] = None
    first_run_id: Optional[str] = None


class MonitorItem(OctenBaseModel):
    """A result or page checked by a run, or an event (events add ``event_type`` and ``detected_at``)."""

    event_type: Optional[str] = None
    event_id: Optional[str] = None
    monitor_id: Optional[str] = None
    run_id: Optional[str] = None
    detected_at: Optional[str] = None
    url: Optional[str] = None
    title: Optional[str] = None
    change_status: Optional[str] = None
    notified: Optional[bool] = None
    delivered: Optional[bool] = None
    fields: Optional[Dict[str, Any]] = None
    changed: Optional[Dict[str, Any]] = None
    judgment: Optional[Dict[str, Any]] = None
    highlight: Optional[str] = None
    highlight_truncated: Optional[bool] = None
    full_content: Optional[str] = None
    full_content_truncated: Optional[bool] = None
    content_preview: Optional[str] = None
    authors: Optional[str] = None
    time_published: Optional[str] = None
    previous_detected_at: Optional[str] = None
    images: Optional[List[Dict[str, Any]]] = None
    filtered: Optional[str] = None
    rule: Optional[Any] = None
    error: Optional[Any] = None


class MonitorRun(OctenBaseModel):
    run_id: str
    monitor_id: Optional[str] = None
    kind: Optional[str] = None
    status: Optional[str] = None
    scheduled_at: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    skip_reason: Optional[str] = None
    error_code: Optional[str] = None
    items_total: Optional[int] = None
    items_changed: Optional[int] = None
    items_notified: Optional[int] = None
    usage: Optional[Dict[str, Any]] = None
    items: Optional[List[MonitorItem]] = None


class MonitorListData(OctenBaseModel):
    monitors: List[Monitor]
    next_cursor: Optional[str] = None
    total: Optional[int] = None


class MonitorRunListData(OctenBaseModel):
    runs: List[MonitorRun]
    next_cursor: Optional[str] = None


class MonitorEvent(MonitorItem):
    """A notified change, as listed by ``list_events``; unlike a run item it always has an id."""

    event_id: str


class MonitorEventListData(OctenBaseModel):
    events: List[MonitorEvent]
    next_cursor: Optional[str] = None


class MonitorDeleteData(OctenBaseModel):
    monitor_id: str
    status: Optional[str] = None


class MonitorTriggerData(OctenBaseModel):
    run_id: str
    status: Optional[str] = None


class _Envelope(OctenBaseModel):
    code: Optional[int] = None
    msg: Optional[str] = None
    request_id: Optional[str] = None


class MonitorResponse(_Envelope):
    data: Monitor


class MonitorListResponse(_Envelope):
    data: MonitorListData


class MonitorRunResponse(_Envelope):
    data: MonitorRun


class MonitorRunListResponse(_Envelope):
    data: MonitorRunListData


class MonitorEventListResponse(_Envelope):
    data: MonitorEventListData


class MonitorDeleteResponse(_Envelope):
    data: MonitorDeleteData


class MonitorTriggerResponse(_Envelope):
    data: MonitorTriggerData


class MonitorWebhookPayload(OctenBaseModel):
    """Body Octen POSTs to a monitor's webhook after a run that generated events."""

    event_type: Optional[str] = None
    monitor_id: Optional[str] = None
    run_id: Optional[str] = None
    detected_at: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    items: List[MonitorItem] = Field(default_factory=list)
