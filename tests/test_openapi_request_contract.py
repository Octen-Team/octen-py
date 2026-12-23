"""Request side of the public API contract: every body field and query parameter the SDK sends.

Source: tests/data/openapi/openapi.json (the public OpenAPI snapshot). Accepted gaps live in
tests/data/openapi/known_diffs.json; an entry that no longer matches a gap fails the suite.
"""

import asyncio
import inspect
import json
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Set, Tuple

import pytest

from octen import AsyncOcten, Octen
from octen.core.exceptions import OctenValidationError
from octen.models import (
    chat,
    design_search,
    embedding,
    extract,
    image_search,
    monitor,
    place_search,
    search,
    search_agent,
    video_search,
    vl_embedding,
)
from octen.utils import constants

DATA = Path(__file__).parent / "data" / "openapi"
SPEC = json.loads((DATA / "openapi.json").read_text(encoding="utf-8"))
SCHEMAS = SPEC["components"]["schemas"]
KNOWN_DIFFS = json.loads((DATA / "known_diffs.json").read_text(encoding="utf-8"))
KNOWN = {(d["path"], d["only_in"]) for d in KNOWN_DIFFS}
SCALARS = {"string", "integer", "number", "boolean"}


# --- schema walking ----------------------------------------------------------------


def _deref(schema: Dict[str, Any], defs: Dict[str, Any]) -> Dict[str, Any]:
    while isinstance(schema, dict) and "$ref" in schema:
        schema = defs[schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def _shape(schema: Dict[str, Any], defs: Dict[str, Any]) -> Tuple[str, Any]:
    """Reduce a JSON schema node to ("object", props), ("array", items), ("map", values), ("scalar", None) or ("opaque", None)."""
    schema = _deref(schema, defs)
    alternatives = schema.get("anyOf") or schema.get("oneOf")
    if alternatives:
        # Optional[X] is X here: the SDK drops None from bodies, so only the field names matter.
        rest = [a for a in alternatives if _deref(a, defs).get("type") != "null"]
        return _shape(rest[0], defs) if len(rest) == 1 else ("opaque", None)
    if "allOf" in schema:
        props: Dict[str, Any] = {}
        for part in schema["allOf"]:
            kind, part_props = _shape(part, defs)
            if kind != "object":
                return "opaque", None
            props.update(part_props)
        props.update(schema.get("properties", {}))
        return "object", props
    kind = schema.get("type")
    if isinstance(kind, list):
        rest = [k for k in kind if k != "null"]
        kind = rest[0] if len(rest) == 1 else None
    if "properties" in schema:
        return "object", schema["properties"]
    if kind == "object":
        values = schema.get("additionalProperties")
        return ("map", values) if isinstance(values, dict) and values else ("opaque", None)
    if kind == "array" and schema.get("items"):
        return "array", schema["items"]
    return ("scalar", None) if kind in SCALARS else ("opaque", None)


def _gap(path: str, only_in: str, out: List[str], used: Set[Tuple[str, str]]) -> None:
    if (path, only_in) in KNOWN:
        used.add((path, only_in))
    else:
        out.append(f"{path}: only in the {'SDK' if only_in == 'sdk' else 'spec'}")


def _walk(spec: Any, sdk: Any, sdk_defs: Dict[str, Any], path: str, out: List[str], used: Set[Tuple[str, str]]) -> None:
    spec_kind, spec_child = _shape(spec, SCHEMAS)
    sdk_kind, sdk_child = _shape(sdk, sdk_defs)
    # Unions and free-form objects carry no field list on one side, so there is nothing to compare below them.
    if "opaque" in (spec_kind, sdk_kind):
        return
    if spec_kind != sdk_kind:
        out.append(f"{path}: shape differs (sdk {sdk_kind}, spec {spec_kind})")
    elif spec_kind == "object":
        for name in sorted(set(spec_child) | set(sdk_child)):
            child = f"{path}.{name}"
            if name not in spec_child:
                _gap(child, "sdk", out, used)
            elif name not in sdk_child:
                _gap(child, "spec", out, used)
            else:
                _walk(spec_child[name], sdk_child[name], sdk_defs, child, out, used)
    elif spec_kind == "array":
        _walk(spec_child, sdk_child, sdk_defs, f"{path}[]", out, used)
    elif spec_kind == "map":
        _walk(spec_child, sdk_child, sdk_defs, f"{path}{{*}}", out, used)


def _json(value: Any) -> str:
    """Compare as JSON: in Python True == 1."""
    return json.dumps(value, sort_keys=True)


def _default_gaps(spec: Any, sdk: Any, sdk_defs: Dict[str, Any], path: str, checked: List[int]) -> List[str]:
    """Fields whose SDK default is not the documented one. No SDK default means the API applies its own."""
    spec_kind, spec_child = _shape(spec, SCHEMAS)
    sdk_kind, sdk_child = _shape(sdk, sdk_defs)
    if spec_kind != sdk_kind:
        return []
    if spec_kind in ("array", "map"):
        return _default_gaps(spec_child, sdk_child, sdk_defs, f"{path}[]", checked)
    if spec_kind != "object":
        return []
    out: List[str] = []
    for name in sorted(set(spec_child) & set(sdk_child)):
        child = f"{path}.{name}"
        default = sdk_child[name].get("default")
        documented = _deref(spec_child[name], SCHEMAS)
        if default is not None:
            checked.append(id(sdk_child[name]))
            # A field with one legal value may have no documented default.
            only_value = "default" not in documented and _json(documented.get("enum")) == _json([default])
            if not only_value and _json(default) != _json(documented.get("default")):
                out.append(f"{child}: sdk {default!r}, spec {documented.get('default')!r}")
        out += _default_gaps(spec_child[name], sdk_child[name], sdk_defs, child, checked)
    return out


def compare_model(schema_name: str, model: Any, used: Set[Tuple[str, str]]) -> List[str]:
    sdk = model.model_json_schema(mode="validation")
    out: List[str] = []
    _walk(SCHEMAS[schema_name], sdk, sdk.get("$defs", {}), schema_name, out, used)
    return out


# --- what the SDK sends where --------------------------------------------------------


class Body(NamedTuple):
    path: str
    method: str
    schema: str
    model: Any
    resource: str
    call: str
    # Method parameter -> body field it fills; None marks a path parameter.
    renames: Dict[str, Optional[str]]
    # Parameters outside this set go into the named nested object (Broad Search's search_options).
    nest: Optional[Tuple[str, Set[str]]]
    sample: Dict[str, Any]


BODIES = [
    Body("/search", "post", "SearchRequest", search.SearchRequest, "search", "search", {}, None, {"query": "q"}),
    Body("/search-premier", "post", "SearchRequest", search.PremierSearchRequest, "search", "search_premier", {}, None,
         {"query": "q"}),
    Body("/news-search", "post", "NewsSearchRequest", search.NewsSearchRequest, "search", "news_search", {}, None,
         {"query": "q"}),
    Body("/business-search", "post", "BusinessSearchRequest", search.BusinessSearchRequest, "search", "business_search",
         {}, None, {"query": "q"}),
    Body("/pulse-search", "post", "PulseSearchRequest", search.PulseSearchRequest, "search", "pulse_search", {}, None,
         {"query": "q"}),
    Body("/broad-search", "post", "BroadSearchRequest", search.BroadSearchRequest, "search", "broad_search", {},
         ("search_options", {"query", "max_queries"}), {"query": "q"}),
    Body("/place-search", "post", "PlaceSearchRequest", place_search.PlaceSearchRequest, "place_search", "search", {},
         None, {"query": "q"}),
    Body("/design-search", "post", "DesignSearchRequest", design_search.DesignSearchRequest, "design_search", "search",
         {}, None, {"query": "q"}),
    Body("/image-search", "post", "ImageSearchRequest", image_search.ImageSearchRequest, "image_search", "search",
         {"query": "inputs", "image_url": "inputs"}, None, {"query": "q"}),
    Body("/video-search", "post", "VideoSearchRequest", video_search.VideoSearchRequest, "video_search", "search",
         {"query": "inputs"}, None, {"query": "q"}),
    Body("/extract", "post", "ExtractRequest", extract.ExtractRequest, "extract", "extract",
         {"request_timeout": "timeout"}, None, {"urls": ["https://example.com"]}),
    Body("/embedding", "post", "EmbeddingRequest", embedding.EmbeddingRequest, "embedding", "create", {}, None,
         {"input": ["a"]}),
    Body("/vl-embedding", "post", "VLEmbeddingRequest", vl_embedding.VLEmbeddingRequest, "vl_embedding", "create",
         {"contents": "input"}, None, {"model": "octen-vl-embedding", "contents": [{"text": "a"}]}),
    Body("/v1/chat/completions", "post", "ChatCompletionRequest", chat.ChatRequest, "chat", "create",
         {"reasoning_effort": "reasoning", "reasoning_max_tokens": "reasoning"}, None,
         {"model": "m", "messages": [{"role": "user", "content": "hi"}]}),
    Body("/monitors", "post", "MonitorCreateRequest", monitor.MonitorCreateRequest, "monitors", "create", {}, None,
         {"type": "topic", "topic": {"query": "q"}}),
    Body("/monitors/{id}", "patch", "MonitorUpdateRequest", monitor.MonitorUpdateRequest, "monitors", "update",
         {"monitor_id": None}, None, {"monitor_id": "mon_1", "status": "paused"}),
    Body("/v1/agent", "post", "SearchAgentRequest", search_agent.SearchAgentRequest, "search_agent", "create", {},
         None, {"messages": [{"role": "user", "content": "q"}]}),
]

# Chat tools are a oneOf in the spec, so each variant is compared on its own.
COMPONENTS = [
    ("ChatFunctionTool", chat.Tool),
    ("ChatOctenSearchTool", chat.OctenSearchTool),
    ("ChatOctenBroadSearchTool", chat.OctenBroadSearchTool),
]

# Reached only through a union (message content), where the walk stops.
UNION_MEMBERS = [
    ("CacheControl", chat.CacheControl),
]


def tool_variant_gaps(used: Set[Tuple[str, str]]) -> List[str]:
    """Chat tool types: the spec's discriminator values against the SDK's tool models."""
    spec_tags = set(SCHEMAS["ChatToolDefinition"]["discriminator"]["mapping"])
    sdk_tags = {model.model_fields["type"].default for _, model in COMPONENTS}
    out: List[str] = []
    for tag in sorted(sdk_tags - spec_tags):
        _gap(f"ChatToolDefinition{{{tag}}}", "sdk", out, used)
    for tag in sorted(spec_tags - sdk_tags):
        _gap(f"ChatToolDefinition{{{tag}}}", "spec", out, used)
    return out


class Query(NamedTuple):
    path: str
    method: str
    resource_method: str
    path_params: Set[str]
    # Each call's kwargs and the query parameters of the spec it must not send.
    calls: List[Tuple[Dict[str, Any], Set[str]]]
    # Removed parameters whose slot stays so later positional arguments keep binding; setting one must raise.
    removed: Set[str] = set()
    resource: str = "monitors"


QUERIES = [
    Query("/monitors", "get", "list", set(), [
        ({"status": "active", "limit": 1, "cursor": "c", "name": "n"}, {"page_no"}),
        ({"page_no": 1}, {"status", "limit", "cursor", "name"}),
    ]),
    Query("/monitors/{id}", "get", "get", {"monitor_id"}, [({"monitor_id": "mon_1"}, set())]),
    Query("/monitors/{id}", "delete", "delete", {"monitor_id"}, [({"monitor_id": "mon_1"}, set())]),
    Query("/monitors/{id}/trigger", "post", "trigger", {"monitor_id"}, [({"monitor_id": "mon_1"}, set())]),
    Query("/monitors/{id}/runs", "get", "list_runs", {"monitor_id"}, [
        ({"monitor_id": "mon_1", "status": "completed", "order_by": "time_asc", "only_changed": True,
          "only_notified": True, "limit": 1, "cursor": "c"}, set()),
    ], {"only_changes"}),
    Query("/monitors/{id}/runs/{run_id}", "get", "get_run", {"monitor_id", "run_id"},
          [({"monitor_id": "mon_1", "run_id": "run_1"}, set())]),
    Query("/monitors/{id}/events", "get", "list_events", {"monitor_id"}, [
        ({"monitor_id": "mon_1", "run_id": "r", "order_by": "time_asc", "limit": 1, "cursor": "c"}, set()),
    ]),
    Query("/v1/agent/{task_id}", "get", "get", {"task_id"}, [({"task_id": "agent-1"}, set())], set(), "search_agent"),
]


class _Sent(Exception):
    pass


class _Recorder:
    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    def request(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        raise _Sent()


class _AsyncRecorder(_Recorder):
    async def request(self, **kwargs: Any) -> Any:  # type: ignore[override]
        self.calls.append(kwargs)
        raise _Sent()


def _send(flavour: str, resource: str, method: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
    """Call one SDK method on a client whose transport records the request instead of sending it."""
    if flavour == "sync":
        recorder: _Recorder = _Recorder()
        target = getattr(Octen(api_key="k"), resource)
        target._client = recorder
        with pytest.raises(_Sent):
            getattr(target, method)(**kwargs)
    else:
        recorder = _AsyncRecorder()
        target = getattr(AsyncOcten(api_key="k"), resource)
        target._client = recorder

        async def run() -> None:
            await getattr(target, method)(**kwargs)

        with pytest.raises(_Sent):
            asyncio.run(run())
    assert len(recorder.calls) == 1
    return recorder.calls[0]


def _resource_classes(resource: str) -> List[Tuple[str, Any]]:
    return [("sync", type(getattr(Octen(api_key="k"), resource))),
            ("async", type(getattr(AsyncOcten(api_key="k"), resource)))]


def _params(cls: Any, method: str) -> List[str]:
    return [p for p in inspect.signature(getattr(cls, method)).parameters if p not in ("self", "timeout")]


def _url(path: str) -> str:
    return path.replace("{id}", "mon_1").replace("{run_id}", "run_1").replace("{task_id}", "agent-1")


def _spec_query_params(path: str, method: str) -> Set[str]:
    params = (_deref(p, SPEC["components"].get("parameters", {})) for p in SPEC["paths"][path][method].get("parameters", []))
    return {p["name"] for p in params if p.get("in") == "query"}


def _spec_body_ref(path: str, method: str) -> Optional[str]:
    body = SPEC["paths"][path][method].get("requestBody")
    return body["content"]["application/json"]["schema"]["$ref"] if body else None


def _method_gaps(body: Body, cls: Any, used: Set[Tuple[str, str]]) -> List[str]:
    """Method parameters (after renames) against the body's top-level fields."""
    fields: Set[str] = set()
    nested: Set[str] = set()
    for name in _params(cls, body.call):
        target = body.renames.get(name, name)
        if target is None:
            continue
        if body.nest and target not in body.nest[1]:
            nested.add(target)
            target = body.nest[0]
        fields.add(target)
    out: List[str] = []
    _, spec_props = _shape(SCHEMAS[body.schema], SCHEMAS)
    for name, spec_names, prefix in [(None, set(spec_props), body.schema)] + (
        [(body.nest[0], set(_shape(spec_props[body.nest[0]], SCHEMAS)[1]), f"{body.schema}.{body.nest[0]}")]
        if body.nest else []
    ):
        sdk_names = fields if name is None else nested
        for field in sorted(sdk_names - spec_names):
            _gap(f"{prefix}.{field}", "sdk", out, used)
        for field in sorted(spec_names - sdk_names):
            _gap(f"{prefix}.{field}", "spec", out, used)
    return [f"{cls.__name__}.{body.call}(): {gap}" for gap in out]


# --- tests ---------------------------------------------------------------------------


@pytest.mark.parametrize("body", BODIES, ids=[f"{b.method.upper()} {b.path}" for b in BODIES])
def test_request_model_fields_match_the_spec(body):
    assert compare_model(body.schema, body.model, set()) == []


@pytest.mark.parametrize("schema,model", COMPONENTS + UNION_MEMBERS, ids=[c[0] for c in COMPONENTS + UNION_MEMBERS])
def test_component_fields_match_the_spec(schema, model):
    assert compare_model(schema, model, set()) == []


def test_sdk_defaults_match_the_spec():
    out: List[str] = []
    declared: Set[Tuple[str, str]] = set()
    compared: Set[Tuple[str, str]] = set()
    for name, model in [(b.schema, b.model) for b in BODIES] + COMPONENTS + UNION_MEMBERS:
        sdk = model.model_json_schema(mode="validation")
        defs = sdk.get("$defs", {})
        checked: List[int] = []
        out += _default_gaps(SCHEMAS[name], sdk, defs, name, checked)
        fields = {
            id(prop): (owner, field)
            for owner, schema in [(model.__name__, sdk), *defs.items()]
            for field, prop in schema.get("properties", {}).items()
            if prop.get("default") is not None
        }
        declared.update(fields.values())
        compared.update(fields[i] for i in checked)
    assert out == []
    assert {("BroadSearchOptions", "count"), ("JSONSchema", "strict")} <= compared
    # The walk stops at unions; a default behind one needs its own entry in the lists above.
    assert sorted(declared - compared) == []


@pytest.mark.parametrize("sdk, documented, reported", [
    ({"default": 5}, {"default": 10}, True),
    ({"default": 5}, {}, True),
    ({"default": True}, {"default": 1}, True),
    ({"default": 0}, {"default": False}, True),
    ({"default": 1}, {"enum": [True]}, True),
    ({"default": "text"}, {"enum": ["text", "md"]}, True),
    ({"default": "text"}, {"enum": ["text"], "default": "md"}, True),
    ({"default": "text"}, {"enum": ["text"]}, False),
    ({"default": True}, {"default": True}, False),
    ({}, {"default": 10}, False),
])
def test_default_comparison_reports_only_real_differences(sdk, documented, reported):
    # Same type on both sides, so only the default can differ. Nested once to cover the recursion.
    def nest(prop):
        field = {"type": "object", "properties": {"b": {"type": "string", **prop}}}
        return {"type": "object", "properties": {"a": {"type": "array", "items": field}}}

    assert bool(_default_gaps(nest(documented), nest(sdk), {}, "M", [])) is reported


def test_chat_tool_types_match_the_spec():
    assert tool_variant_gaps(set()) == []


@pytest.mark.parametrize("body", BODIES, ids=[f"{b.method.upper()} {b.path}" for b in BODIES])
def test_method_parameters_match_the_spec(body):
    gaps = [g for _, cls in _resource_classes(body.resource) for g in _method_gaps(body, cls, set())]
    assert gaps == []


@pytest.mark.parametrize("flavour", ["sync", "async"])
@pytest.mark.parametrize("body", BODIES, ids=[f"{b.method.upper()} {b.path}" for b in BODIES])
def test_body_is_sent_to_the_documented_operation(body, flavour):
    assert _spec_body_ref(body.path, body.method) == f"#/components/schemas/{body.schema}"
    sent = _send(flavour, body.resource, body.call, body.sample)
    assert (sent["method"], sent["endpoint"]) == (body.method.upper(), _url(body.path))


@pytest.mark.parametrize("flavour", ["sync", "async"])
@pytest.mark.parametrize("query", QUERIES, ids=[f"{q.method.upper()} {q.path}" for q in QUERIES])
def test_query_parameters_match_the_spec(query, flavour):
    assert _spec_body_ref(query.path, query.method) is None
    documented = _spec_query_params(query.path, query.method)
    for _, cls in _resource_classes(query.resource):
        offered = set(_params(cls, query.resource_method)) - query.path_params - query.removed
        assert offered == documented, f"{cls.__name__}.{query.resource_method}()"
    for name in query.removed:
        kwargs = dict(query.calls[0][0], **{name: True})
        with pytest.raises(TypeError, match=name):
            _send(flavour, query.resource, query.resource_method, kwargs)
    for kwargs, not_sent in query.calls:
        sent = _send(flavour, query.resource, query.resource_method, kwargs)
        assert (sent["method"], sent["endpoint"]) == (query.method.upper(), _url(query.path))
        assert set(sent.get("params") or {}) == documented - not_sent


def test_every_endpoint_the_sdk_calls_is_compared():
    compared = {b.path for b in BODIES} | {q.path for q in QUERIES}
    endpoints = {v for k, v in vars(constants).items() if k.startswith("ENDPOINT_")}
    assert endpoints - compared == set()


@pytest.mark.parametrize("field", sorted(SCHEMAS["MonitorUpdateRequest"]["properties"]))
def test_update_monitor_null_is_refused_exactly_where_the_spec_refuses_it(field):
    prop = SCHEMAS["MonitorUpdateRequest"]["properties"][field]
    nullable = "null" in (prop.get("type") if isinstance(prop.get("type"), list) else [prop.get("type")])
    if nullable:
        sent = _send("sync", "monitors", "update", {"monitor_id": "mon_1", field: None})
        assert sent["json"] == {field: None}
    else:
        target = Octen(api_key="k").monitors
        target._client = _Recorder()
        with pytest.raises(OctenValidationError, match=f"{field} can't be null"):
            target.update("mon_1", **{field: None})


def test_known_diffs_are_well_formed_and_still_needed():
    seen = set()
    for entry in KNOWN_DIFFS:
        assert set(entry) == {"path", "only_in", "reason"}, entry
        assert entry["only_in"] in ("sdk", "spec"), entry
        assert entry["reason"].strip(), entry
        assert (entry["path"], entry["only_in"]) not in seen, entry
        seen.add((entry["path"], entry["only_in"]))
    used: Set[Tuple[str, str]] = set()
    for body in BODIES:
        compare_model(body.schema, body.model, used)
        for _, cls in _resource_classes(body.resource):
            _method_gaps(body, cls, used)
    for schema, model in COMPONENTS:
        compare_model(schema, model, used)
    tool_variant_gaps(used)
    assert sorted(KNOWN - used) == [], "listed in known_diffs.json but no longer a gap; remove the entry"
