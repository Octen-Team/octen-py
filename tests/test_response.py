"""Shared HTTP response helpers: message extraction, Retry-After, error mapping."""

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest

from octen.core.exceptions import (
    OctenAPIError,
    OctenAuthenticationError,
    OctenRateLimitError,
)
from octen.core.response import (
    extract_error_message,
    make_http_error,
    parse_retry_after,
    validate_success_payload,
)

NOW = datetime(2026, 9, 8, tzinfo=timezone.utc)


class TestExtractErrorMessage:
    def test_prefers_msg_then_message_then_detail(self):
        payload = {"msg": "from msg", "message": "from message", "detail": "from detail"}
        assert extract_error_message(payload, "", 400, "Bad Request") == "from msg"
        assert (
            extract_error_message({"message": "m", "detail": "d"}, "", 400, "Bad Request") == "m"
        )
        assert extract_error_message({"detail": "d"}, "", 400, "Bad Request") == "d"

    def test_recurses_into_a_nested_error_object(self):
        payload = {"error": {"message": "inner detail"}}
        assert extract_error_message(payload, "", 400, "Bad Request") == "inner detail"

    def test_accepts_a_string_error_value(self):
        assert extract_error_message({"error": "plain"}, "", 400, "Bad Request") == "plain"

    def test_keeps_plain_text_when_json_is_absent(self):
        assert (
            extract_error_message(None, "  upstream exploded  ", 502, "Bad Gateway")
            == "upstream exploded"
        )

    def test_truncates_plain_text_at_500_characters(self):
        message = extract_error_message(None, "x" * 900, 502, "Bad Gateway")
        assert len(message) == 500

    def test_falls_back_to_status_and_reason(self):
        assert extract_error_message(None, "", 418, "I'm a teapot") == "HTTP 418: I'm a teapot"
        assert extract_error_message({"code": 3}, "", 418, "I'm a teapot") == "HTTP 418: I'm a teapot"

    def test_ignores_empty_and_non_string_values(self):
        assert extract_error_message({"msg": ""}, "", 400, "Bad Request") == "HTTP 400: Bad Request"
        assert extract_error_message({"msg": 42}, "", 400, "Bad Request") == "HTTP 400: Bad Request"

    def test_does_not_loop_on_a_self_referential_payload(self):
        payload = {}
        payload["error"] = payload
        assert extract_error_message(payload, "", 400, "Bad Request") == "HTTP 400: Bad Request"


class TestParseRetryAfter:
    def test_delta_seconds(self):
        assert parse_retry_after("2", now=NOW) == 2.0

    def test_zero_is_allowed(self):
        assert parse_retry_after("0", now=NOW) == 0.0

    def test_http_date(self):
        when = format_datetime(NOW + timedelta(seconds=3))
        assert parse_retry_after(when, now=NOW) == pytest.approx(3.0, abs=1.0)

    def test_a_past_http_date_floors_at_zero(self):
        when = format_datetime(NOW - timedelta(seconds=30))
        assert parse_retry_after(when, now=NOW) == 0.0

    def test_invalid_values_return_none(self):
        assert parse_retry_after("whenever", now=NOW) is None
        assert parse_retry_after("-5", now=NOW) is None
        assert parse_retry_after("", now=NOW) is None
        assert parse_retry_after(None, now=NOW) is None

    def test_a_malformed_date_does_not_raise(self):
        assert parse_retry_after("Mon, 99 Xxx 2026 99:99:99 GMT", now=NOW) is None


class TestMakeHttpError:
    def test_401_becomes_an_authentication_error(self):
        err = make_http_error(401, {}, {"msg": "bad key"}, "", "Unauthorized")
        assert isinstance(err, OctenAuthenticationError)
        assert err.message == "bad key"

    def test_429_carries_the_retry_after_delta(self):
        err = make_http_error(429, {"retry-after": "2"}, {"msg": "slow"}, "", "Too Many Requests")
        assert isinstance(err, OctenRateLimitError)
        assert err.retry_after == 2.0

    def test_429_carries_the_retry_after_date(self):
        when = format_datetime(NOW + timedelta(seconds=5))
        err = make_http_error(
            429, {"retry-after": when}, {"msg": "slow"}, "", "Too Many Requests", now=NOW
        )
        assert err.retry_after == pytest.approx(5.0, abs=1.0)

    def test_429_with_an_invalid_header_has_no_retry_after(self):
        err = make_http_error(
            429, {"retry-after": "whenever"}, {"msg": "slow"}, "", "Too Many Requests"
        )
        assert isinstance(err, OctenRateLimitError)
        assert err.retry_after is None

    def test_other_statuses_become_api_errors_carrying_the_payload(self):
        payload = {"error": {"message": "nested"}}
        err = make_http_error(400, {}, payload, "", "Bad Request", request_id="req-1")
        assert type(err) is OctenAPIError
        assert err.message == "nested"
        assert err.status_code == 400
        assert err.response_data == payload
        assert err.request_id == "req-1"

    def test_preserves_a_raw_non_dict_json_body(self):
        err = make_http_error(400, {}, ["a", "b"], '["a", "b"]', "Bad Request")
        assert err.response_data == ["a", "b"]


class TestValidateSuccessPayload:
    @pytest.mark.parametrize("payload", [None, [], {}, 7, "text", [{"a": 1}]])
    def test_rejects_anything_but_a_non_empty_object(self, payload):
        with pytest.raises(OctenAPIError) as excinfo:
            validate_success_payload(payload, 200, None)
        assert excinfo.value.status_code == 200

    def test_returns_the_payload_when_the_code_is_zero(self):
        payload = {"code": 0, "data": {"a": 1}}
        assert validate_success_payload(payload, 200, None) == payload

    def test_returns_the_payload_when_there_is_no_code(self):
        payload = {"choices": [{"message": {"content": "hi"}}]}
        assert validate_success_payload(payload, 200, None) == payload

    def test_rejects_a_non_zero_numeric_code(self):
        with pytest.raises(OctenAPIError) as excinfo:
            validate_success_payload({"code": 7, "msg": "bad"}, 200, "req-2")
        assert excinfo.value.status_code == 200
        assert excinfo.value.message == "bad"
        assert excinfo.value.request_id == "req-2"

    def test_a_bool_code_is_not_a_numeric_code(self):
        payload = {"code": True, "data": {}}
        assert validate_success_payload(payload, 200, None) == payload

    @pytest.mark.parametrize("code", ["7", None])
    def test_a_string_or_null_code_is_left_to_the_response_model(self, code):
        payload = {"code": code, "data": {}}
        assert validate_success_payload(payload, 200, None) == payload


class TestRetryDelay:
    """RetryHandler must use a Retry-After of 0 rather than falling back."""

    def test_retry_after_zero_is_honoured(self):
        from octen.core.retry import RetryHandler

        handler = RetryHandler(max_retries=3, base_delay=5.0)
        error = OctenRateLimitError(message="slow", retry_after=0.0)
        assert handler._calculate_delay(0, error) == 0.0

    def test_retry_after_is_capped_at_max_delay(self):
        from octen.core.retry import RetryHandler

        handler = RetryHandler(max_retries=3, base_delay=1.0, max_delay=30.0)
        error = OctenRateLimitError(message="slow", retry_after=3600.0)
        assert handler._calculate_delay(0, error) == 30.0

    def test_missing_retry_after_uses_exponential_backoff(self):
        from octen.core.retry import RetryHandler

        handler = RetryHandler(max_retries=3, base_delay=2.0, max_delay=30.0)
        error = OctenRateLimitError(message="slow", retry_after=None)
        assert handler._calculate_delay(1, error) == 4.0
