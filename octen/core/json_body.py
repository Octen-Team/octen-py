"""Checks on JSON request bodies before they are sent."""

import math
from decimal import Decimal
from typing import Any, Dict

from pydantic import BaseModel

from .exceptions import OctenValidationError


def check_finite(value: Any, path: str = "") -> None:
    """Raise OctenValidationError if a request body holds NaN or infinity.

    JSON has no such numbers: they would be sent as null or as an invalid body.
    """
    if (isinstance(value, float) and not math.isfinite(value)) or (
        isinstance(value, Decimal) and not value.is_finite()
    ):
        raise OctenValidationError(
            f"{path or 'request body'} must be a finite number, got {value!r}"
        )
    if isinstance(value, dict):
        for key, child in value.items():
            check_finite(key, f"{path} key" if path else "key")
            check_finite(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple, set, frozenset)):
        for i, child in enumerate(value):
            check_finite(child, f"{path}[{i}]")


def json_body(model: BaseModel, **kwargs: Any) -> Dict[str, Any]:
    """Dump a request model for sending, rejecting NaN and infinity anywhere in it.

    JSON mode writes them as null, even inside a caller's own models, so check the Python dump first.
    """
    try:
        preview = model.model_dump(**kwargs)
    except Exception:  # Python mode fails on some values JSON mode accepts, e.g. a set of models.
        preview = None
    check_finite(preview)
    return model.model_dump(mode="json", **kwargs)
