"""Monitor API resource: watch a topic or pages on a schedule and read what changed."""

from typing import TYPE_CHECKING, Any, Dict, List, NamedTuple, Optional, Type, TypeVar, Union, cast
from urllib.parse import quote

from .._not_given import NOT_GIVEN, NotGiven
from ..core.exceptions import OctenValidationError
from ..core.json_body import json_body
from ..models.monitor import (
    MonitorCreateRequest,
    MonitorDeleteResponse,
    MonitorEventListResponse,
    MonitorListResponse,
    MonitorResponse,
    MonitorRunListResponse,
    MonitorRunResponse,
    MonitorTriggerResponse,
    MonitorUpdateRequest,
)
from ..utils.constants import ENDPOINT_MONITORS
from .base import Resource

if TYPE_CHECKING:
    from ..core.http_client import HTTPClient

M = TypeVar("M")

# Fields the API can't set to null.
_NON_NULLABLE = frozenset({"status", "type", "topic", "page", "schedule"})

_ONLY_CHANGES_REMOVED = (
    "list_runs() no longer takes only_changes: pass only_changed=True for runs with changes "
    "or only_notified=True for runs that generated events"
)


class _Call(NamedTuple):
    method: str
    endpoint: str
    json: Optional[Dict[str, Any]]
    params: Optional[Dict[str, Any]]
    idempotent: bool
    operation: str
    timeout: Optional[float]


def _path_id(name: str, value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise OctenValidationError(f"{name} must not be blank")
    if value in (".", ".."):
        # Left as-is by quote() and then resolved as a path segment by the HTTP client.
        raise OctenValidationError(f"{name} must not be '.' or '..'")
    try:
        return quote(value, safe="")
    except UnicodeEncodeError:  # a lone surrogate, e.g. an emoji cut in half
        raise OctenValidationError(f"{name} must be valid Unicode text") from None


def _int(name: str, value: Any) -> None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
        raise OctenValidationError(f"{name} must be an integer")


def _limit(value: Optional[int], high: int) -> Optional[int]:
    _int("limit", value)
    if value is not None and not 1 <= value <= high:
        raise OctenValidationError(f"limit must be between 1 and {high}")
    return value


def _params(**values: Any) -> Dict[str, Any]:
    return {k: v for k, v in values.items() if v is not None}


class MonitorsResource(Resource):
    """Monitor API (``client.monitors``).

    ``create``, ``update``, ``delete`` and ``trigger`` are not retried once the request
    may have reached the server (only on 429 or a connection error before sending),
    because the API has no idempotency key. After a timeout or a 5xx on one of them,
    check with ``get`` or ``list`` before trying again.
    """

    # --- request builders, shared with AsyncMonitorsResource ---

    def _create_call(self, fields: Dict[str, Any], timeout: Optional[float]) -> _Call:
        request = self._build_request(MonitorCreateRequest, "create monitor", **_params(**fields))
        body = json_body(request, exclude_none=True)
        return _Call("POST", ENDPOINT_MONITORS, body, None, False, "create monitor", timeout)

    def _list_call(self, status, limit, cursor, name, page_no, timeout) -> _Call:
        _limit(limit, 100)
        _int("page_no", page_no)
        if page_no is not None:
            if cursor is not None:
                raise OctenValidationError("page_no and cursor can't be used together")
            if not 1 <= page_no <= 10000:
                raise OctenValidationError("page_no must be between 1 and 10000")
        params = _params(status=status, limit=limit, cursor=cursor, name=name, page_no=page_no)
        return _Call("GET", ENDPOINT_MONITORS, None, params, True, "list monitors", timeout)

    def _get_call(self, monitor_id: str, timeout) -> _Call:
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}"
        return _Call("GET", path, None, None, True, "get monitor", timeout)

    def _update_call(self, monitor_id: str, fields: Dict[str, Any], timeout) -> _Call:
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}"
        given = {k: v for k, v in fields.items() if not isinstance(v, NotGiven)}
        for key in _NON_NULLABLE:
            if key in given and given[key] is None:
                raise OctenValidationError(f"{key} can't be null; leave it out to keep it unchanged")
        request = self._build_request(MonitorUpdateRequest, "update monitor", **given)
        body = json_body(request, exclude_unset=True)
        return _Call("PATCH", path, body, None, False, "update monitor", timeout)

    def _delete_call(self, monitor_id: str, timeout) -> _Call:
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}"
        return _Call("DELETE", path, None, None, False, "delete monitor", timeout)

    def _trigger_call(self, monitor_id: str, timeout) -> _Call:
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}/trigger"
        return _Call("POST", path, None, None, False, "trigger monitor", timeout)

    def _list_runs_call(self, monitor_id, status, order_by, removed, only_changed, only_notified, limit, cursor,
                        timeout) -> _Call:
        if removed is not None:
            raise TypeError(_ONLY_CHANGES_REMOVED)
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}/runs"
        _limit(limit, 100)
        params = _params(status=status, order_by=order_by, only_changed=only_changed, only_notified=only_notified,
                         limit=limit, cursor=cursor)
        return _Call("GET", path, None, params, True, "list monitor runs", timeout)

    def _get_run_call(self, monitor_id: str, run_id: str, timeout) -> _Call:
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}/runs/{_path_id('run_id', run_id)}"
        return _Call("GET", path, None, None, True, "get monitor run", timeout)

    def _list_events_call(self, monitor_id, run_id, order_by, limit, cursor, timeout) -> _Call:
        path = f"{ENDPOINT_MONITORS}/{_path_id('monitor_id', monitor_id)}/events"
        _limit(limit, 20)
        params = _params(run_id=run_id, order_by=order_by, limit=limit, cursor=cursor)
        return _Call("GET", path, None, params, True, "list monitor events", timeout)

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

    # --- public methods ---

    def create(
        self,
        type: str,
        topic: Optional[Union[Dict[str, Any], Any]] = None,
        page: Optional[Union[Dict[str, Any], Any]] = None,
        name: Optional[str] = None,
        condition: Optional[str] = None,
        schedule: Optional[Union[Dict[str, Any], Any]] = None,
        webhook: Optional[Union[Dict[str, Any], Any]] = None,
        email: Optional[Union[Dict[str, Any], Any]] = None,
        metadata: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> MonitorResponse:
        """Create a ``topic`` monitor (new results for a query) or a ``page`` monitor (changes to up to 10 URLs).

        The first run starts right away and records a baseline. With a webhook, the response
        carries ``data.webhook.secret`` once; store it to verify deliveries.

        Example:
            >>> m = client.monitors.create(type="topic", topic={"query": "solid-state batteries"},
            ...                            schedule={"interval": "1d"})
            >>> m.data.monitor_id
        """
        fields = {"type": type, "topic": topic, "page": page, "name": name, "condition": condition,
                      "schedule": schedule, "webhook": webhook, "email": email, "metadata": metadata}
        return self._send(self._create_call(fields, timeout), MonitorResponse)

    def list(
        self,
        status: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        name: Optional[str] = None,
        page_no: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> MonitorListResponse:
        """List monitors, newest first. Pass ``data.next_cursor`` as ``cursor`` for the next page."""
        return self._send(self._list_call(status, limit, cursor, name, page_no, timeout), MonitorListResponse)

    def get(self, monitor_id: str, timeout: Optional[float] = None) -> MonitorResponse:
        """Get a monitor by id."""
        return self._send(self._get_call(monitor_id, timeout), MonitorResponse)

    def update(
        self,
        monitor_id: str,
        *,
        status: Any = NOT_GIVEN,
        name: Any = NOT_GIVEN,
        type: Any = NOT_GIVEN,
        condition: Any = NOT_GIVEN,
        topic: Any = NOT_GIVEN,
        page: Any = NOT_GIVEN,
        schedule: Any = NOT_GIVEN,
        webhook: Any = NOT_GIVEN,
        email: Any = NOT_GIVEN,
        metadata: Any = NOT_GIVEN,
        timeout: Optional[float] = None,
    ) -> MonitorResponse:
        """Update a monitor; only the fields you pass are sent.

        ``None`` sends ``null``, which removes ``condition``, ``webhook``, ``email`` or
        ``metadata``, regenerates ``name`` from the updated settings (as does ``""``), and
        resets a ``topic`` sub-field to its default. ``status="paused"`` pauses the monitor and
        ``status="active"`` resumes it. ``webhook={"rotate_secret": True}`` returns a new secret.
        ``type`` can't be changed: the current type has no effect, a different one returns 400100.
        """
        fields = {"status": status, "name": name, "type": type, "condition": condition, "topic": topic,
                  "page": page, "schedule": schedule, "webhook": webhook, "email": email, "metadata": metadata}
        return self._send(self._update_call(monitor_id, fields, timeout), MonitorResponse)

    def delete(self, monitor_id: str, timeout: Optional[float] = None) -> MonitorDeleteResponse:
        """Delete a monitor and stop its runs. This can't be undone; to stop it for a while, pause it."""
        return self._send(self._delete_call(monitor_id, timeout), MonitorDeleteResponse)

    def trigger(self, monitor_id: str, timeout: Optional[float] = None) -> MonitorTriggerResponse:
        """Run a monitor once, outside its schedule. Fails with code 409101 while a run is in progress."""
        return self._send(self._trigger_call(monitor_id, timeout), MonitorTriggerResponse)

    def list_runs(
        self,
        monitor_id: str,
        status: Optional[str] = None,
        order_by: Optional[str] = None,
        only_changes: None = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        *,
        only_changed: Optional[bool] = None,
        only_notified: Optional[bool] = None,
    ) -> MonitorRunListResponse:
        """List a monitor's runs, including runs that found no changes.

        ``only_changed=True`` returns only runs with changes (``items_changed`` > 0);
        ``only_notified=True`` only runs that generated events (``items_notified`` > 0).
        ``only_changes`` was removed and raises TypeError; its slot keeps ``limit`` and
        ``cursor`` where positional calls expect them.
        """
        call = self._list_runs_call(monitor_id, status, order_by, only_changes, only_changed, only_notified, limit,
                                    cursor, timeout)
        return self._send(call, MonitorRunListResponse)

    def get_run(self, monitor_id: str, run_id: str, timeout: Optional[float] = None) -> MonitorRunResponse:
        """Get a run with every result or page it checked."""
        return self._send(self._get_run_call(monitor_id, run_id, timeout), MonitorRunResponse)

    def list_events(
        self,
        monitor_id: str,
        run_id: Optional[str] = None,
        order_by: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> MonitorEventListResponse:
        """List the events a monitor generated (a content preview; the full content is on the run)."""
        return self._send(self._list_events_call(monitor_id, run_id, order_by, limit, cursor, timeout), MonitorEventListResponse)


__all__: List[str] = ["MonitorsResource"]
