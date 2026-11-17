"""Shared httpx -> Octen transport error mapping for the sync and async clients."""

from typing import Optional

import httpx

from .exceptions import OctenConnectionError, OctenError, OctenTimeoutError

# Failures before any request bytes could have gone out. Every other transport
# failure counts as "may have been sent" (spec §5.9: unknown counts as sent).
NOT_SENT_ERRORS = (httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ConnectError)


def map_transport_error(e: httpx.HTTPError, timeout: Optional[float]) -> OctenError:
    """Map an httpx failure to the Octen exception, recording ``request_sent``."""
    request_sent = not isinstance(e, NOT_SENT_ERRORS)
    if isinstance(e, httpx.TimeoutException):
        return OctenTimeoutError(
            message=f"Request timed out: {str(e)}",
            timeout=timeout,
            request_sent=request_sent,
        )
    if isinstance(e, httpx.ConnectError):
        return OctenConnectionError(
            message=f"Connection failed: {str(e)}",
            request_sent=request_sent,
        )
    return OctenConnectionError(
        message=f"HTTP error occurred: {str(e)}",
        request_sent=request_sent,
    )
