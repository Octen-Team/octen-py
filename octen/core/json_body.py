"""Checks on JSON request bodies before they are sent."""

import dataclasses
import math
from decimal import Decimal
from typing import Any, Dict, Optional, Set

from pydantic import BaseModel

from .exceptions import OctenValidationError

_SEQUENCES = (list, tuple, set, frozenset)


def check_finite(value: Any, path: str = "", _parents: Optional[Set[int]] = None) -> None:
    """Raise OctenValidationError if a request body holds NaN or infinity.

    JSON has no such numbers: they would be sent as null or as an invalid body.
    Walks models, dicts and sequences as they are, without running any serializer.
    """
    if (isinstance(value, float) and not math.isfinite(value)) or (
        isinstance(value, Decimal) and not value.is_finite()
    ):
        raise OctenValidationError(
            f"{path or 'request body'} must be a finite number, got {value!r}"
        )
    if isinstance(value, BaseModel):
        fields = type(value).model_fields
        children = [
            (f.alias or name, value.__dict__[name])
            for name, f in fields.items()
            if not f.exclude and name in value.__dict__
        ]
        children += list((value.__pydantic_extra__ or {}).items())
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        children = [(f.name, getattr(value, f.name)) for f in dataclasses.fields(value)]
    elif isinstance(value, dict):
        children = list(value.items())
    elif isinstance(value, _SEQUENCES):
        children = list(enumerate(value))
    else:
        return
    parents = set() if _parents is None else _parents
    if id(value) in parents:
        return  # A cycle: leave it to the JSON encoder, which reports it.
    parents.add(id(value))
    for key, child in children:
        if isinstance(value, _SEQUENCES):
            check_finite(child, f"{path}[{key}]", parents)
            continue
        check_finite(key, f"{path} key" if path else "key", parents)
        check_finite(child, f"{path}.{key}" if path else str(key), parents)
    parents.discard(id(value))


def json_body(
    model: BaseModel, *, exclude_none: bool = False, exclude_unset: bool = False
) -> Dict[str, Any]:
    """Dump a request model for sending, rejecting NaN and infinity anywhere in it.

    JSON mode writes them as null, even inside a caller's own models, so check the model first.
    """
    try:
        check_finite(model)
    except RecursionError:
        raise OctenValidationError("request body is nested too deeply to check") from None
    return model.model_dump(mode="json", exclude_none=exclude_none, exclude_unset=exclude_unset)
