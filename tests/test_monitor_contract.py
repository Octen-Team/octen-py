"""Every documented Monitor response property is declared on the SDK model with a compatible type.

Schemas: tests/data/monitors/openapi_schemas.json, cut from the public OpenAPI spec (2026-11-30).
An undeclared property still parses (extra="allow") but reading it raises AttributeError when
the server omits it, and a wrong type rejects a valid response, so both are checked here.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Union, get_args, get_origin

import pytest
from pydantic import BaseModel

from octen.models import monitor as m

SPEC = json.loads((Path(__file__).parent / "data" / "monitors" / "openapi_schemas.json").read_text(encoding="utf-8"))
SCHEMAS = SPEC["schemas"]

# OpenAPI schema -> SDK model that parses it.
MAPPING = {
    "Monitor": m.Monitor,
    "MonitorListItem": m.Monitor,
    "MonitorCreateData": m.Monitor,
    "MonitorUpdateData": m.Monitor,
    "MonitorRun": m.MonitorRun,
    "MonitorRunSummary": m.MonitorRun,
    "MonitorRunItem": m.MonitorItem,
    "MonitorEvent": m.MonitorEvent,
    "MonitorWebhookItem": m.MonitorItem,
    "MonitorListData": m.MonitorListData,
    "MonitorRunListData": m.MonitorRunListData,
    "MonitorEventListData": m.MonitorEventListData,
    "MonitorWebhookPayload": m.MonitorWebhookPayload,
}


def _resolve(prop: Dict[str, Any]) -> Dict[str, Any]:
    for key in ("allOf", "anyOf", "oneOf"):
        if key in prop:
            return {"type": "object"} if any("$ref" in p for p in prop[key]) else prop[key][0]
    if "$ref" in prop:
        return {"type": "object"}
    return prop


def _json_types(prop: Dict[str, Any]) -> List[str]:
    t = _resolve(prop).get("type", "object")
    return [x for x in (t if isinstance(t, list) else [t]) if x != "null"]


def _python_types(annotation: Any) -> List[Any]:
    if get_origin(annotation) is Union:
        return [a for a in get_args(annotation) if a is not type(None)]
    return [annotation]


def _compatible(json_type: str, py: Any) -> bool:
    if py is Any:
        return True
    origin = get_origin(py) or py
    if json_type == "string":
        return py is str
    if json_type == "integer":
        return py is int
    if json_type == "number":
        return py in (int, float)
    if json_type == "boolean":
        return py is bool
    if json_type == "array":
        return origin in (list, List)
    if json_type == "object":
        return origin in (dict, Dict) or (isinstance(py, type) and issubclass(py, BaseModel))
    return False


CASES = [(schema, name) for schema in MAPPING for name in SCHEMAS[schema].get("properties", {})]


@pytest.mark.parametrize("schema,prop", CASES, ids=[f"{s}.{p}" for s, p in CASES])
def test_documented_property_is_declared_with_a_compatible_type(schema, prop):
    model = MAPPING[schema]
    assert prop in model.model_fields, f"{model.__name__} does not declare {prop} ({schema})"
    annotation = model.model_fields[prop].annotation
    for json_type in _json_types(SCHEMAS[schema]["properties"][prop]):
        assert any(_compatible(json_type, py) for py in _python_types(annotation)), (
            f"{model.__name__}.{prop} is {annotation}, the spec says {json_type}"
        )
