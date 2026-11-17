"""RetryHandler: the retry_after_send switch.

A failure after the request was sent (a client-side timeout, or the connection
dropping while the response comes back) may land after the server already
served and billed the call, so callers can turn off retrying it. Failures
before sending and status-code retries are unaffected.
"""

import pytest

from octen.core.exceptions import (
    OctenAPIError,
    OctenConnectionError,
    OctenRateLimitError,
    OctenTimeoutError,
)
from octen.core.retry import AsyncRetryHandler, RetryHandler


def count_calls_raising(handler, exc):
    calls = 0

    def func():
        nonlocal calls
        calls += 1
        raise exc

    with pytest.raises(type(exc)):
        handler.execute(func)
    return calls


async def count_calls_raising_async(handler, exc):
    calls = 0

    async def func():
        nonlocal calls
        calls += 1
        raise exc

    with pytest.raises(type(exc)):
        await handler.execute_async(func)
    return calls


def sent_timeout():
    return OctenTimeoutError("t", request_sent=True)


def unsent_timeout():
    return OctenTimeoutError("t", request_sent=False)


def sent_conn():
    return OctenConnectionError("c", request_sent=True)


def unsent_conn():
    return OctenConnectionError("c", request_sent=False)


CASES_OFF = [
    (sent_timeout, 1),
    (unsent_timeout, 3),
    (sent_conn, 1),
    (unsent_conn, 3),
    (lambda: OctenConnectionError("c"), 1),  # unknown → treated as sent
    (lambda: OctenTimeoutError("t"), 1),
    (lambda: OctenAPIError("s", status_code=503), 3),
    (lambda: OctenAPIError("s", status_code=408), 3),
    (lambda: OctenRateLimitError("s", retry_after=0), 3),
    (lambda: OctenAPIError("s", status_code=400), 1),
]

CASES_DEFAULT = [
    (sent_timeout, 3),
    (unsent_timeout, 3),
    (sent_conn, 3),
    (unsent_conn, 3),
    (lambda: OctenConnectionError("c"), 3),
    (lambda: OctenTimeoutError("t"), 3),
    (lambda: OctenAPIError("s", status_code=503), 3),
    (lambda: OctenAPIError("s", status_code=408), 3),
    (lambda: OctenRateLimitError("s", retry_after=0), 3),
    (lambda: OctenAPIError("s", status_code=400), 1),
]


@pytest.mark.parametrize("make_exc,expected", CASES_DEFAULT)
def test_default_matches_0_11_1(make_exc, expected):
    h = RetryHandler(max_retries=2, base_delay=0)
    assert h.retry_after_send is True
    assert count_calls_raising(h, make_exc()) == expected


@pytest.mark.parametrize("make_exc,expected", CASES_OFF)
def test_retry_after_send_disabled(make_exc, expected):
    h = RetryHandler(max_retries=2, base_delay=0, retry_after_send=False)
    assert count_calls_raising(h, make_exc()) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("make_exc,expected", CASES_DEFAULT)
async def test_async_default_matches_0_11_1(make_exc, expected):
    h = AsyncRetryHandler(max_retries=2, base_delay=0)
    assert await count_calls_raising_async(h, make_exc()) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("make_exc,expected", CASES_OFF)
async def test_async_retry_after_send_disabled(make_exc, expected):
    h = AsyncRetryHandler(max_retries=2, base_delay=0, retry_after_send=False)
    assert await count_calls_raising_async(h, make_exc()) == expected


def test_request_sent_defaults_to_none():
    assert OctenTimeoutError("t").request_sent is None
    assert OctenConnectionError("c").request_sent is None
