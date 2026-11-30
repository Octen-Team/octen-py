"""Resource base class"""

from typing import TYPE_CHECKING, Any, Dict, Type, TypeVar, Union

from pydantic import ValidationError

from ..core.exceptions import OctenAPIError, OctenValidationError, has_secret, mask_secrets

if TYPE_CHECKING:
    from ..core.async_http_client import AsyncHTTPClient
    from ..core.http_client import HTTPClient

M = TypeVar("M")


class Resource:
    """Base class for all resource classes

    Encapsulates API endpoints and provides business logic layer interface.

    The two helpers below are the SDK's public exception boundary. Every
    resource method funnels through them so callers can write one
    ``except OctenValidationError`` for bad input and one
    ``except OctenAPIError`` for a response that cannot be trusted, without
    knowing that pydantic or httpx exist.

    Attributes:
        _client: HTTP client instance (sync or async — the resource only ever
            calls ``request``/``stream_request`` on it, and the async
            subclasses await the result)
    """

    def __init__(self, client: Union["HTTPClient", "AsyncHTTPClient"]):
        """Initialize resource

        Args:
            client: HTTP client instance
        """
        self._client = client

    def _build_request(self, model_cls: Type[M], operation: str, **fields: Any) -> M:
        """Build a request model, converting value errors into OctenValidationError.

        Applies to values of parameters that already bound successfully. A wrong
        *call shape* — unknown keyword, duplicate or extra positional — still
        raises Python's own TypeError before we get here, which is correct: that
        is a programming error in the call, not invalid data.
        """
        try:
            return model_cls(**fields)
        except ValidationError as exc:
            failure = exc
        # A caller may pass back a response's webhook config, secret included; pydantic quotes it.
        if has_secret(fields):
            raise OctenValidationError(
                f"{operation} request failed validation: "
                + mask_secrets(f"{failure.error_count()} error(s) at {[e.get('loc') for e in failure.errors()]}"),
                errors=mask_secrets(failure.errors()),
            ) from None
        raise OctenValidationError(
            f"{operation} request failed validation: {failure}",
            errors=failure.errors(),
        ) from failure

    def _parse_response(self, model_cls: Type[M], operation: str, payload: Dict[str, Any]) -> M:
        """Build a response model from a 2xx body, or raise OctenAPIError.

        The core layer has already established that the body is a non-empty
        object with a non-failing code. If it still cannot build the endpoint's
        model, the response is malformed — which is an API problem, not a
        validation problem, so it must not reach the caller as a pydantic error
        or an internal TypeError. The original exception stays on ``__cause__``.
        """
        try:
            return model_cls(**payload)
        except OctenAPIError:
            raise
        except (ValidationError, TypeError) as exc:
            failure = exc
        # pydantic quotes (and may abbreviate) its input, which can cut the prefix off a secret, so
        # a body holding a webhook secret gets neither the details nor the chained cause.
        secret = has_secret(payload)
        detail = "details omitted: the body holds a webhook signing secret" if secret else str(failure)
        error = OctenAPIError(
            message=f"{operation} returned malformed successful response: {detail}",
            status_code=200,
            response_data=payload,
        )
        raise error from (None if secret else failure)
