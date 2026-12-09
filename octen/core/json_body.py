"""Checks on JSON request bodies before they are sent."""

import math
from typing import Any

from .exceptions import OctenValidationError


def check_finite(value: Any, path: str = "") -> None:
    """Raise OctenValidationError if a request body holds NaN or infinity.

    JSON has no such numbers: pydantic would send null and httpx would refuse the body.
    """
    if isinstance(value, float) and not math.isfinite(value):
        raise OctenValidationError(
            f"{path or 'request body'} must be a finite number, got {value!r}"
        )
    if isinstance(value, dict):
        for key, child in value.items():
            check_finite(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple)):
        for i, child in enumerate(value):
            check_finite(child, f"{path}[{i}]")
