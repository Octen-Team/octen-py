"""verify_webhook against the test data in the Monitor Webhooks docs (tests/data/webhook_vector.json)."""

import json
from pathlib import Path

import pytest

from octen import MonitorWebhookPayload, OctenWebhookVerificationError, verify_webhook

V = json.loads((Path(__file__).parent / "data" / "webhook_vector.json").read_text(encoding="utf-8"))
BODY = V["body"].encode("utf-8")
TS = int(V["timestamp"])


def headers(signature=V["signature"], timestamp=V["timestamp"]):
    return {"X-Octen-Signature": signature, "X-Octen-Timestamp": timestamp}


def test_w1_docs_vector_passes():
    verify_webhook(BODY, headers(), V["secret"], now=TS)


def test_w2_changed_body_fails():
    tampered = BODY.replace(b"849", b"848", 1)
    with pytest.raises(OctenWebhookVerificationError, match="signature"):
        verify_webhook(tampered, headers(), V["secret"], now=TS)


@pytest.mark.parametrize("offset", [301, -301])
def test_w3_timestamp_outside_tolerance_fails(offset):
    with pytest.raises(OctenWebhookVerificationError, match="timestamp"):
        verify_webhook(BODY, headers(), V["secret"], now=TS + offset)


def test_w3_tolerance_is_adjustable():
    verify_webhook(BODY, headers(), V["secret"], now=TS + 301, tolerance=600)


def test_w4_signature_without_prefix_fails():
    with pytest.raises(OctenWebhookVerificationError):
        verify_webhook(BODY, headers(signature=V["signature"][len("sha256="):]), V["secret"], now=TS)


def test_w5_secret_with_wrong_prefix_fails():
    with pytest.raises(OctenWebhookVerificationError, match="secret"):
        verify_webhook(BODY, headers(), V["secret"].replace("octen_whsec_", "whsec_"), now=TS)


@pytest.mark.parametrize(
    "secret",
    [
        "octen_whsec_" + "W" * 52,  # outside base32hex 0-9A-V
        "octen_whsec_" + "0" * 51,  # wrong length
        "octen_whsec_" + V["secret"][len("octen_whsec_"):].lower(),  # the alphabet is uppercase
    ],
    ids=["bad-char", "bad-length", "lowercase"],
)
def test_w6_malformed_secret_fails(secret):
    with pytest.raises(OctenWebhookVerificationError, match="secret"):
        verify_webhook(BODY, headers(), secret, now=TS)


def test_w7_header_names_are_case_insensitive():
    lower = {"x-octen-signature": V["signature"], "x-octen-timestamp": V["timestamp"]}
    verify_webhook(BODY, lower, V["secret"], now=TS)


@pytest.mark.parametrize("missing", ["X-Octen-Signature", "X-Octen-Timestamp"])
def test_w7_missing_header_fails(missing):
    h = headers()
    del h[missing]
    with pytest.raises(OctenWebhookVerificationError, match=missing.lower()):
        verify_webhook(BODY, h, V["secret"], now=TS)


def test_w7_non_numeric_timestamp_fails():
    with pytest.raises(OctenWebhookVerificationError, match="timestamp"):
        verify_webhook(BODY, headers(timestamp="soon"), V["secret"], now=TS)


@pytest.mark.parametrize(
    "call",
    [
        lambda: verify_webhook(BODY + b" ", headers(), V["secret"], now=TS),
        lambda: verify_webhook(BODY, headers(), V["secret"], now=TS + 999),
        lambda: verify_webhook(BODY, headers(), V["secret"][:-1], now=TS),
        lambda: verify_webhook(BODY, {}, V["secret"], now=TS),
    ],
)
def test_w8_errors_do_not_contain_the_secret(call):
    with pytest.raises(OctenWebhookVerificationError) as exc:
        call()
    assert V["secret"][len("octen_whsec_"):][:20] not in str(exc.value)


def test_body_must_be_bytes():
    with pytest.raises(TypeError):
        verify_webhook(V["body"], headers(), V["secret"], now=TS)


def test_payload_model_parses_the_docs_example():
    p = MonitorWebhookPayload(**json.loads(V["body"]))
    assert p.event_type == "monitor.run.completed" and p.monitor_id == "mon_123"
    assert p.items[0].changed["price"]["current"] == 849
    assert p.metadata == {"team": "pricing"}


def test_non_ascii_signature_is_a_verification_error():
    # hmac.compare_digest raises TypeError for non-ASCII str; a forged header must not crash the receiver.
    with pytest.raises(OctenWebhookVerificationError):
        verify_webhook(BODY, headers(signature="sha256=é"), V["secret"], now=TS)


def test_non_ascii_digits_in_timestamp_are_a_verification_error():
    # int() accepts Arabic-Indic digits; the signed payload uses the header bytes, so reject them.
    arabic = "".join(chr(0x0660 + int(d)) for d in V["timestamp"])
    with pytest.raises(OctenWebhookVerificationError, match="timestamp"):
        verify_webhook(BODY, headers(timestamp=arabic), V["secret"], now=TS)


@pytest.mark.parametrize("ts", ["9" * 5000, "9" * 400])
def test_oversized_timestamp_is_a_verification_error(ts):
    # int() of 5000 digits raises ValueError (3.11+); 400 digits overflows float subtraction.
    with pytest.raises(OctenWebhookVerificationError, match="timestamp"):
        verify_webhook(BODY, headers(timestamp=ts), V["secret"], now=float(TS))


@pytest.mark.parametrize("now", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_clock_fails_closed(now):
    with pytest.raises(OctenWebhookVerificationError, match="time"):
        verify_webhook(BODY, headers(), V["secret"], now=now)


@pytest.mark.parametrize("tolerance", [float("nan"), float("inf"), -1])
def test_invalid_tolerance_fails_closed(tolerance):
    with pytest.raises(OctenWebhookVerificationError, match="tolerance"):
        verify_webhook(BODY, headers(), V["secret"], now=TS, tolerance=tolerance)


def test_surrogate_escaped_signature_is_a_verification_error():
    # aiohttp-style surrogateescape decoding of bad header bytes must not crash the receiver.
    bad = b"sha256=\xff\xfe".decode("utf-8", "surrogateescape")
    with pytest.raises(OctenWebhookVerificationError):
        verify_webhook(BODY, headers(signature=bad), V["secret"], now=TS)
