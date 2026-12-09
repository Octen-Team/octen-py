"""Search Agent resource: submit a research task, then read its answer by task id."""

from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type, TypeVar, Union, cast

from pydantic_core import PydanticSerializationError

from ..core.exceptions import OctenValidationError
from ..core.json_body import json_body
from ..models.search_agent import SearchAgentRequest, SearchAgentResponse, SearchAgentTask
from ..utils.constants import ENDPOINT_AGENT
from .base import Resource
from .monitors import _Call, _params, _path_id

if TYPE_CHECKING:
    from ..core.http_client import HTTPClient

M = TypeVar("M")


class SearchAgentResource(Resource):
    """Search Agent API (``client.search_agent``).

    ``create`` is not retried once the request may have reached the server (only on 429 or a
    connection error before sending), because each call starts a new billed task.
    """

    def _create_call(self, fields: Dict[str, Any], timeout: Optional[float]) -> _Call:
        request = self._build_request(SearchAgentRequest, "create search agent task", **_params(**fields))
        try:
            body = json_body(request, exclude_none=True)
        except PydanticSerializationError as exc:  # e.g. a Python object inside response_format.schema
            raise OctenValidationError(f"create search agent task request is not JSON: {exc}") from exc
        return _Call("POST", ENDPOINT_AGENT, body, None, False, "create search agent task", timeout)

    def _get_call(self, task_id: str, timeout: Optional[float]) -> _Call:
        path = f"{ENDPOINT_AGENT}/{_path_id('task_id', task_id)}"
        return _Call("GET", path, None, None, True, "get search agent task", timeout)

    def _send(self, call: _Call, model: Type[M]) -> M:
        data = cast("HTTPClient", self._client).request(
            method=call.method,
            endpoint=call.endpoint,
            json=call.json,
            params=call.params,
            timeout=call.timeout,
            idempotent=call.idempotent,
        )
        return self._parse_response(model, call.operation, data)

    def create(
        self,
        messages: List[Union[Dict[str, Any], Any]],
        tier: Optional[str] = None,
        response_format: Optional[Union[Dict[str, Any], Any]] = None,
        previous_task_id: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> SearchAgentResponse:
        """Submit a task. Read its answer with ``get(task_id)`` until ``status`` is no longer queued or running.

        ``tier`` is ``auto`` (the API default), ``low``, ``medium`` or ``high``. Pass the
        ``task_id`` of an earlier task as ``previous_task_id`` to ask a follow-up.

        Example:
            >>> task = client.search_agent.create([{"role": "user", "content": "Who won the 2025 Nobel Prize in Physics?"}])
            >>> client.search_agent.get(task.task_id).status
        """
        fields = {"messages": messages, "tier": tier, "response_format": response_format,
                  "previous_task_id": previous_task_id}
        return self._send(self._create_call(fields, timeout), SearchAgentResponse)

    def get(self, task_id: str, timeout: Optional[float] = None) -> SearchAgentTask:
        """Get a task by id. Unknown or expired ids raise ``OctenAPIError`` with status 404."""
        return self._send(self._get_call(task_id, timeout), SearchAgentTask)
