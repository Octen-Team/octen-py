"""Retry logic handler"""

import time
from typing import Callable, TypeVar, Set
from .exceptions import OctenAPIError, OctenTimeoutError, OctenConnectionError

T = TypeVar("T")


class RetryHandler:
    """Retry handler with exponential backoff strategy

    Attributes:
        max_retries: Maximum number of retries
        base_delay: Base delay time (seconds)
        max_delay: Maximum delay time (seconds)
        retry_after_send: Whether failures after the request may have been sent
            (a client-side timeout, or the connection dropping mid-response) are
            retried. Such a call may already have been served and billed, so
            callers can opt out; failures known not to be sent are always retried.
    """

    RETRYABLE_STATUS_CODES: Set[int] = {
        408,  # Request Timeout
        429,  # Too Many Requests
        500,  # Internal Server Error
        502,  # Bad Gateway
        503,  # Service Unavailable
        504,  # Gateway Timeout
    }

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        retry_after_send: bool = True,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.retry_after_send = retry_after_send

    def execute(self, func: Callable[[], T], idempotent: bool = True) -> T:
        """Execute function with auto retry on failure

        Args:
            func: Function to execute
            idempotent: False for calls that must not run twice, see ``_should_retry``

        Returns:
            Function return value

        Raises:
            Exception from last attempt
        """
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                return func()
            except (OctenAPIError, OctenTimeoutError, OctenConnectionError) as e:
                last_exception = e

                if not self._should_retry(e, attempt, idempotent):
                    raise

                if attempt < self.max_retries:
                    delay = self._calculate_delay(attempt, e)
                    time.sleep(delay)

        if last_exception:
            raise last_exception

    def _should_retry(self, error: Exception, attempt: int, idempotent: bool = True) -> bool:
        """Determine if should retry

        Args:
            error: Occurred error
            attempt: Current attempt number (starts from 0)
            idempotent: False for writes without an idempotency key (Monitor
                create/update/delete/trigger): retried only on 429 or when the
                request surely was not sent, whatever ``retry_after_send`` says.

        Returns:
            Whether should retry
        """
        if attempt >= self.max_retries:
            return False

        if isinstance(error, (OctenTimeoutError, OctenConnectionError)):
            # request_sent None (unknown) counts as sent.
            if not idempotent:
                return error.request_sent is False
            return self.retry_after_send or error.request_sent is False

        if isinstance(error, OctenAPIError):
            if not idempotent:
                return error.status_code == 429
            if error.status_code in self.RETRYABLE_STATUS_CODES:
                return True

        return False

    def _calculate_delay(self, attempt: int, error: Exception) -> float:
        """Calculate delay time (exponential backoff)

        Args:
            attempt: Current attempt number (starts from 0)
            error: Occurred error

        Returns:
            Delay time (seconds)
        """
        if isinstance(error, OctenAPIError) and error.status_code == 429:
            # `is not None`, not truthiness: Retry-After: 0 means retry now.
            retry_after = getattr(error, "retry_after", None)
            if retry_after is not None:
                return min(retry_after, self.max_delay)

        delay = self.base_delay * (2**attempt)

        return min(delay, self.max_delay)


class AsyncRetryHandler(RetryHandler):
    """Async retry handler"""

    async def execute_async(self, func: Callable[[], T], idempotent: bool = True) -> T:
        """Execute function asynchronously with auto retry on failure

        Args:
            func: Async function to execute
            idempotent: False for calls that must not run twice, see ``_should_retry``

        Returns:
            Function return value

        Raises:
            Exception from last attempt
        """
        import asyncio

        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                return await func()
            except (OctenAPIError, OctenTimeoutError, OctenConnectionError) as e:
                last_exception = e

                if not self._should_retry(e, attempt, idempotent):
                    raise

                if attempt < self.max_retries:
                    delay = self._calculate_delay(attempt, e)
                    await asyncio.sleep(delay)

        if last_exception:
            raise last_exception
