"""Verify Monitor webhook deliveries.

Algorithm from https://docs.octen.ai/api-reference/monitor-webhooks (Verify the Signature):
signature = "sha256=" + hex(HMAC-SHA256(key, timestamp + "." + raw body)), where key is the
32 bytes decoded from the secret (base32hex after the "octen_whsec_" prefix).
"""

import base64
import hashlib
import hmac
import math
import time
from typing import Mapping, Optional

from .core.exceptions import OctenWebhookVerificationError

SIGNATURE_HEADER = "x-octen-signature"
TIMESTAMP_HEADER = "x-octen-timestamp"
_PREFIX = "octen_whsec_"
_B32HEX = "0123456789ABCDEFGHIJKLMNOPQRSTUV"
# base32hex -> standard base32, so the standard library decodes it on Python 3.8 too.
_TO_STD = str.maketrans(_B32HEX, "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")


def _key(secret: str) -> bytes:
    if not isinstance(secret, str) or not secret.startswith(_PREFIX):
        raise OctenWebhookVerificationError("webhook secret must start with octen_whsec_")
    encoded = secret[len(_PREFIX):]
    if len(encoded) != 52 or any(c not in _B32HEX for c in encoded):
        raise OctenWebhookVerificationError("webhook secret is malformed")
    key = base64.b32decode(encoded.translate(_TO_STD) + "====")
    if len(key) != 32:
        raise OctenWebhookVerificationError("webhook secret is malformed")
    return key


def _header(headers: Mapping[str, str], name: str) -> str:
    for key, value in headers.items():
        if key.lower() == name:
            return value
    raise OctenWebhookVerificationError(f"missing {name} header")


def verify_webhook(
    body: bytes,
    headers: Mapping[str, str],
    secret: str,
    *,
    tolerance: int = 300,
    now: Optional[float] = None,
) -> None:
    """Verify that a Monitor webhook request came from Octen.

    Args:
        body: The raw request body bytes, exactly as received (don't re-serialize the JSON).
        headers: The request headers; names are matched case-insensitively.
        secret: The monitor's ``webhook.secret`` (``octen_whsec_...``).
        tolerance: Maximum age of ``X-Octen-Timestamp`` in seconds, either direction.
        now: Current Unix time; defaults to ``time.time()``.

    Raises:
        OctenWebhookVerificationError: The request must be rejected (answer 401).

    Example:
        >>> verify_webhook(request.get_data(), request.headers, os.environ["OCTEN_WEBHOOK_SECRET"])
    """
    if not isinstance(body, (bytes, bytearray)):
        raise TypeError("body must be the raw request bytes")
    # NaN or infinity would make every timestamp look fresh.
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not (
        math.isfinite(tolerance) and tolerance >= 0
    ):
        raise OctenWebhookVerificationError("tolerance must be a finite, non-negative number of seconds")
    key = _key(secret)
    signature = _header(headers, SIGNATURE_HEADER)
    timestamp = _header(headers, TIMESTAMP_HEADER)
    # Unix seconds have 10 digits until 2286; a longer value can't be inside the tolerance.
    if not (timestamp.isascii() and timestamp.isdigit()) or len(timestamp) > 12:
        raise OctenWebhookVerificationError("x-octen-timestamp is not a Unix timestamp")
    sent_at = int(timestamp)
    current = time.time() if now is None else now
    if not math.isfinite(current):
        raise OctenWebhookVerificationError("the reference time is not a finite number")
    if abs(current - sent_at) > tolerance:
        raise OctenWebhookVerificationError("x-octen-timestamp is outside the tolerance")
    expected = "sha256=" + hmac.new(key, timestamp.encode("ascii") + b"." + bytes(body), hashlib.sha256).hexdigest()
    if not signature.isascii():
        raise OctenWebhookVerificationError("signature does not match")
    if not hmac.compare_digest(expected.encode("ascii"), signature.encode("ascii")):
        raise OctenWebhookVerificationError("signature does not match")


__all__ = ["verify_webhook", "SIGNATURE_HEADER", "TIMESTAMP_HEADER"]
