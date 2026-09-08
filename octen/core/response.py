"""Shared HTTP response handling for the sync and async cores.

Everything here is pure: it takes an already-read status, headers, parsed
payload and body text, and returns a value or an exception. Both HTTP clients
and both stream classes use it, so there is one place that decides what an
error message is, what a valid success body is, and how long to wait after a
429 — rather than four places that drift apart.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Mapping, Optional

from .exceptions import (
    OctenAPIError,
    OctenAuthenticationError,
    OctenRateLimitError,
)

MALFORMED_SUCCESS_MESSAGE = "Expected a non-empty JSON object in successful response"

#: Keys that carry the error message, in the order they win.
_MESSAGE_KEYS = ("msg", "message", "detail")
#: Upper bound on how much of a non-JSON body we keep in the message.
_MAX_RAW_TEXT = 500


def _non_empty_str(value: Any) -> Optional[str]:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _message_from_payload(payload: Any) -> Optional[str]:
    """`msg` -> `message` -> `detail` -> recurse into `error`, or None."""
    seen: set = set()
    node = payload
    while True:
        direct = _non_empty_str(node)
        if direct is not None:
            return direct
        if not isinstance(node, Mapping) or id(node) in seen:
            return None
        seen.add(id(node))
        for key in _MESSAGE_KEYS:
            found = _non_empty_str(node.get(key))
            if found is not None:
                return found
        node = node.get("error")


def extract_error_message(
    payload: Any,
    raw_text: str,
    status_code: int,
    reason_phrase: str,
) -> str:
    """Best available message for a failed response.

    A structured body wins. A body that is not JSON at all keeps up to 500
    characters of its own text — often the only diagnostic an upstream gateway
    gives us. Only then do we fall back to the HTTP status.
    """
    from_payload = _message_from_payload(payload)
    if from_payload is not None:
        return from_payload

    if payload is None:
        text = (raw_text or "").strip()
        if text:
            return text[:_MAX_RAW_TEXT]

    return f"HTTP {status_code}: {reason_phrase}"


def parse_retry_after(value: Optional[str], now: Optional[datetime] = None) -> Optional[float]:
    """Seconds to wait per RFC 9110 Retry-After, or None if it cannot be trusted.

    Accepts non-negative delta-seconds and an HTTP-date. A negative delta, a
    malformed date or junk returns None so the caller keeps its own backoff.
    """
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None

    if text.lstrip("+-").isdigit():
        seconds = float(text)
        return seconds if seconds >= 0 else None

    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError, OverflowError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)

    reference = now or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    return max(0.0, (when - reference).total_seconds())


def make_http_error(
    status_code: int,
    headers: Mapping[str, str],
    payload: Any,
    raw_text: str,
    reason_phrase: str,
    request_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> OctenAPIError:
    """Map a failed response to the Octen exception that describes it."""
    message = extract_error_message(payload, raw_text, status_code, reason_phrase)

    if status_code == 401:
        return OctenAuthenticationError(
            message=message,
            response_data=payload,
            request_id=request_id,
        )

    if status_code == 429:
        return OctenRateLimitError(
            message=message,
            retry_after=parse_retry_after(headers.get("retry-after"), now=now),
            response_data=payload,
            request_id=request_id,
        )

    return OctenAPIError(
        message=message,
        status_code=status_code,
        response_data=payload,
        request_id=request_id,
    )


def validate_success_payload(
    payload: Any,
    status_code: int,
    request_id: Optional[str] = None,
) -> dict:
    """Check a 2xx body and return it, or raise.

    A successful response must carry a non-empty JSON object: `null`, a list, a
    primitive and `{}` are all malformed, and returning any of them let a caller
    treat a broken response as data. An Octen envelope whose numeric ``code`` is
    non-zero is a failure however cheerful its HTTP status was. A string or
    absent ``code`` is left to the endpoint's own response model — that is a
    shape question, not an envelope one.
    """
    if not isinstance(payload, dict) or not payload:
        raise OctenAPIError(
            message=MALFORMED_SUCCESS_MESSAGE,
            status_code=status_code,
            response_data=payload,
            request_id=request_id,
        )

    code = payload.get("code")
    if isinstance(code, (int, float)) and not isinstance(code, bool) and code != 0:
        raise OctenAPIError(
            message=_message_from_payload(payload) or f"API returned code {code}",
            status_code=status_code,
            response_data=payload,
            request_id=request_id,
        )

    return payload
