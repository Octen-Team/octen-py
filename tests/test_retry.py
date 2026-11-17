"""RetryHandler: the retry_on_timeout switch.

A client-side timeout may land after the server already finished and billed
the call, so callers can turn off retrying it; every other retry stays as is.
"""

import pytest

from octen.core.exceptions import OctenAPIError, OctenConnectionError, OctenTimeoutError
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


def test_timeout_retried_by_default():
    h = RetryHandler(max_retries=2, base_delay=0)
    assert count_calls_raising(h, OctenTimeoutError("t")) == 3


def test_timeout_not_retried_when_disabled():
    h = RetryHandler(max_retries=2, base_delay=0, retry_on_timeout=False)
    assert count_calls_raising(h, OctenTimeoutError("t")) == 1


def test_disabled_still_retries_connection_and_503():
    h = RetryHandler(max_retries=2, base_delay=0, retry_on_timeout=False)
    assert count_calls_raising(h, OctenConnectionError("c")) == 3
    assert count_calls_raising(h, OctenAPIError("s", status_code=503)) == 3


@pytest.mark.asyncio
async def test_async_timeout_not_retried_when_disabled():
    h = AsyncRetryHandler(max_retries=2, base_delay=0, retry_on_timeout=False)
    assert await count_calls_raising_async(h, OctenTimeoutError("t")) == 1


@pytest.mark.asyncio
async def test_async_timeout_retried_by_default():
    h = AsyncRetryHandler(max_retries=2, base_delay=0)
    assert await count_calls_raising_async(h, OctenTimeoutError("t")) == 3
