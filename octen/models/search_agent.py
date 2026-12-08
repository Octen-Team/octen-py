"""Search Agent models (``POST /v1/agent`` and ``GET /v1/agent/{task_id}``).

Request checks follow the public OpenAPI spec (SearchAgentRequest). Response enums are kept
as plain strings so values added later still parse.
"""

from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import Field, model_serializer, model_validator

from .base import OctenBaseModel, OctenRequestModel


class SearchAgentTextContentBlock(OctenRequestModel):
    """A text block inside a message's ``content`` list."""

    type: Literal["text"]
    text: Optional[str] = None


class SearchAgentMessage(OctenRequestModel):
    """One message of the conversation sent to the Search Agent."""

    role: Literal["system", "user", "assistant"]
    content: Union[str, List[SearchAgentTextContentBlock]]


class SearchAgentResponseFormat(OctenRequestModel):
    """``{"type": "text"}`` (default) or ``{"type": "json_schema", "schema": {...}}``."""

    type: Optional[Literal["text", "json_schema"]] = None
    # Named schema_ so it does not shadow BaseModel.schema; always sent as "schema".
    schema_: Optional[Dict[str, Any]] = Field(None, alias="schema")

    @model_validator(mode="after")
    def _object_schema(self):
        # API reference: schema is required for json_schema and its top-level type must be object.
        if self.type == "json_schema" and (self.schema_ is None or self.schema_.get("type") != "object"):
            raise ValueError("json_schema needs a schema whose top-level type is 'object'")
        return self

    @model_serializer
    def _serialize(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        if self.type is not None:
            out["type"] = self.type
        if self.schema_ is not None:
            out["schema"] = self.schema_
        return out


class SearchAgentRequest(OctenRequestModel):
    """Body of ``POST /v1/agent``."""

    messages: List[SearchAgentMessage] = Field(..., min_length=1)
    tier: Optional[Literal["auto", "low", "medium", "high"]] = None
    response_format: Optional[SearchAgentResponseFormat] = None
    previous_task_id: Optional[str] = None


class SearchAgentResponse(OctenBaseModel):
    """Returned by ``create``: the new task, always ``queued``."""

    request_id: Optional[str] = None
    task_id: str
    tier: Optional[str] = None
    status: str
    created_at: Optional[int] = None


class SearchAgentUrlCitation(OctenBaseModel):
    url: Optional[str] = None
    title: Optional[str] = None
    start_index: Optional[int] = None
    end_index: Optional[int] = None


class SearchAgentAnnotation(OctenBaseModel):
    type: Optional[str] = None
    url_citation: Optional[SearchAgentUrlCitation] = None


class SearchAgentAnswer(OctenBaseModel):
    """The answer message. With a JSON schema, ``content`` is the JSON text as returned."""

    role: Optional[str] = None
    content: Optional[str] = None
    annotations: Optional[List[SearchAgentAnnotation]] = None


class SearchAgentChoice(OctenBaseModel):
    message: Optional[SearchAgentAnswer] = None


class SearchAgentError(OctenBaseModel):
    code: Optional[str] = None
    message: Optional[str] = None


class SearchAgentMeta(OctenBaseModel):
    latency: Optional[int] = None
    billed_tier: Optional[str] = None
    cost: Optional[float] = None


class SearchAgentTask(OctenBaseModel):
    """Returned by ``get``. ``choices`` is set once ``status`` is ``succeeded``."""

    request_id: Optional[str] = None
    task_id: str
    tier: Optional[str] = None
    status: str
    previous_task_id: Optional[str] = None
    stop_reason: Optional[str] = None
    choices: Optional[List[SearchAgentChoice]] = None
    error: Optional[SearchAgentError] = None
    created_at: Optional[int] = None
    completed_at: Optional[int] = None
    meta: Optional[SearchAgentMeta] = None
