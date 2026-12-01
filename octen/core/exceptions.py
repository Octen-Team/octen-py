"""Octen SDK exception definitions"""

import re
from typing import Optional, Any


class OctenError(Exception):
    """Octen SDK base exception class"""

    def __init__(self, message: str, **kwargs):
        super().__init__(message)
        self.message = message
        for key, value in kwargs.items():
            setattr(self, key, value)


# A Monitor create or update body carries a new webhook signing secret; an error built from it
# must not keep the secret, since errors end up in logs.
_WEBHOOK_SECRET = re.compile(r"octen_whsec_[0-9A-Za-z]+")


def _leaf(value: Any) -> Any:
    if isinstance(value, str):
        return _WEBHOOK_SECRET.sub("octen_whsec_***", value)
    if isinstance(value, dict):
        return {}
    if isinstance(value, list):
        return []
    # Tuples (pydantic error locations) are short, so recursion is fine; a tuple inside a
    # list inside that tuple would recurse without end, which no real input does.
    if isinstance(value, tuple):
        return tuple(mask_secrets(v) for v in value)
    return value


def mask_secrets(value: Any) -> Any:
    """``value`` with every webhook signing secret in its strings replaced by ``octen_whsec_***``.

    Iterative, so a deeply nested body can't raise RecursionError; containers already copied are
    reused, so a self-referential value terminates.
    """
    top = _leaf(value)
    if not isinstance(value, (dict, list)):
        return top
    copies = {id(value): top}
    stack = [(value, top)]
    while stack:
        src, dst = stack.pop()
        pairs = src.items() if isinstance(src, dict) else enumerate(src)
        for key, item in pairs:
            container = isinstance(item, (dict, list))
            seen = container and id(item) in copies
            copy = copies[id(item)] if seen else _leaf(item)
            if isinstance(dst, dict):
                dst[_leaf(key)] = copy
            else:
                dst.append(copy)
            if container and not seen:
                copies[id(item)] = copy
                stack.append((item, copy))
    return top


def has_secret(value: Any) -> bool:
    """Whether any string in ``value`` (keys and tuples included) holds a webhook signing secret."""
    stack = [value]
    seen = set()
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            if _WEBHOOK_SECRET.search(item):
                return True
            continue
        if isinstance(item, (dict, list, tuple)):
            if id(item) in seen:
                continue
            seen.add(id(item))
            if isinstance(item, dict):
                stack.extend(item.keys())
                stack.extend(item.values())
            else:
                stack.extend(item)
    return False


class OctenAPIError(OctenError):
    """API request error

    Attributes:
        message: Error message
        status_code: HTTP status code
        response_data: Decoded response body, with webhook signing secrets
            masked. Not necessarily a dict: a malformed success body or error
            body may be a list, a scalar or None, and it is kept as-is
            otherwise so it stays diagnosable.
        request_id: Request ID (if available)
        code: Numeric business code from the response body, such as 409101
            (a Monitor run is still in progress); None when the body has none.
    """

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response_data: Optional[Any] = None,
        request_id: Optional[str] = None,
    ):
        message = mask_secrets(message)
        super().__init__(message)
        self.status_code = status_code
        self.response_data = mask_secrets(response_data)
        self.request_id = request_id

    @property
    def code(self) -> Optional[int]:
        data = self.response_data
        value = data.get("code") if isinstance(data, dict) else None
        # bool is an int subclass; a JSON true/false is not a code.
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    def __str__(self):
        parts = [self.message]
        if self.status_code:
            parts.append(f"Status: {self.status_code}")
        if self.request_id:
            parts.append(f"Request ID: {self.request_id}")
        return " | ".join(parts)


class OctenTimeoutError(OctenError):
    """Request timeout error"""

    def __init__(
        self,
        message: str = "Request timed out",
        timeout: Optional[float] = None,
        request_sent: Optional[bool] = None,
    ):
        super().__init__(message)
        self.timeout = timeout
        # False: definitely not sent (connect / pool timeout). True: may have reached
        # the server (could not be ruled out). None: not classified (streaming).
        self.request_sent = request_sent

    def __str__(self):
        if self.timeout:
            return f"{self.message} (timeout: {self.timeout}s)"
        return self.message


class OctenConnectionError(OctenError):
    """Connection error"""

    def __init__(
        self,
        message: str = "Connection error occurred",
        request_sent: Optional[bool] = None,
    ):
        super().__init__(message)
        # Same three values as OctenTimeoutError.request_sent (False: not sent).
        self.request_sent = request_sent


class OctenValidationError(OctenError):
    """Data validation error"""

    def __init__(self, message: str, errors: Optional[list] = None):
        super().__init__(message)
        self.errors = errors or []

    def __str__(self):
        if self.errors:
            error_details = "; ".join(str(e) for e in self.errors)
            return f"{self.message}: {error_details}"
        return self.message


class OctenRateLimitError(OctenAPIError):
    """Request rate limit error"""

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: Optional[float] = None,
        **kwargs,
    ):
        super().__init__(message, status_code=429, **kwargs)
        self.retry_after = retry_after


class OctenAuthenticationError(OctenAPIError):
    """Authentication error"""

    def __init__(self, message: str = "Authentication failed", **kwargs):
        super().__init__(message, status_code=401, **kwargs)


class OctenWebhookVerificationError(OctenError):
    """A Monitor webhook request failed signature or timestamp verification; reject it."""


class OctenStreamError(OctenError):
    """Error received inside a streaming SSE response

    This is raised when the server sends an error event within the stream
    (HTTP 200 but contains an error payload).

    Attributes:
        message: Error message from the server
        code: Error code from the server
    """

    def __init__(self, message: str, code: int = 0):
        super().__init__(message)
        self.code = code

    def __str__(self):
        return f"{self.message} (code: {self.code})"
