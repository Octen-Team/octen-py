"""SSE streaming response handlers (sync and async)"""

from __future__ import annotations

import json
from typing import Any, Iterator, List, Optional, TYPE_CHECKING

import httpx

from .exceptions import (
    OctenConnectionError,
    OctenStreamError,
    OctenTimeoutError,
)
from .response import make_http_error

if TYPE_CHECKING:
    from ..models.chat import StreamEvent


_DONE_SENTINEL = "[DONE]"
_DATA_FIELD = "data:"
_TRUNCATED_MESSAGE = (
    "Stream ended before the response was complete "
    "(no [DONE] sentinel and no finish event)"
)


def _is_terminal(event: "StreamEvent") -> bool:
    """True when an event says generation finished.

    ``type == "finish"`` is the typed protocol's signal. An OpenAI-compatible
    chunk says the same thing with ``choices[].finish_reason``, and the endpoint
    is OpenAI-compatible, so both count — otherwise a deployment that ends the
    stream after a finish_reason chunk would look truncated.
    """
    if event.type == "finish":
        return True
    for choice in event.choices or []:
        if getattr(choice, "finish_reason", None) is not None:
            return True
    return False


class _SSEDecoder:
    """Line-oriented SSE decoder shared by :class:`Stream` and :class:`AsyncStream`.

    Owns every framing rule in one place: a ``data:`` field with or without the
    optional space, all of an event's data lines joined with "\\n" and parsed
    once, comments and unknown fields skipped, a blank line dispatching the
    event, and ``[DONE]`` ending the stream. It also tracks whether the stream
    ever said it was finished, so the caller can tell a complete response from
    a truncated one.
    """

    def __init__(self) -> None:
        self._data_lines: List[str] = []
        self.saw_done = False
        self.saw_finish = False

    def feed_line(self, line: str) -> Optional["StreamEvent"]:
        """Consume one line; return an event when the line completed one."""
        if self.saw_done:
            return None

        text = line.rstrip("\r")
        if text.startswith(":"):
            return None
        if text == "":
            return self._dispatch()
        if text.startswith(_DATA_FIELD):
            value = text[len(_DATA_FIELD):]
            if value.startswith(" "):
                value = value[1:]
            self._data_lines.append(value)
        # Any other field (event:, id:, retry:) carries nothing we act on.
        return None

    def close(self) -> Optional["StreamEvent"]:
        """Flush a final event whose trailing blank line never arrived."""
        if self.saw_done:
            return None
        return self._dispatch()

    def assert_complete(self) -> None:
        """Raise unless the stream said it was finished."""
        if not (self.saw_done or self.saw_finish):
            raise OctenStreamError(message=_TRUNCATED_MESSAGE)

    def _dispatch(self) -> Optional["StreamEvent"]:
        from ..models.chat import StreamEvent

        if not self._data_lines:
            return None
        payload = "\n".join(self._data_lines)
        self._data_lines = []

        stripped = payload.strip()
        if stripped == _DONE_SENTINEL:
            self.saw_done = True
            return None
        if not stripped:
            return None

        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            # Skipping this would turn a dropped event into a shorter answer,
            # which the caller cannot detect.
            raise OctenStreamError(
                message=f"Malformed JSON in stream event: {payload[:200]}"
            ) from exc

        try:
            event = StreamEvent(**data)
        except Exception as exc:
            raise OctenStreamError(
                message=f"Stream event did not match the expected shape: {exc}"
            ) from exc

        if _is_terminal(event):
            self.saw_finish = True
        return event


def _stream_error(event: "StreamEvent") -> Optional[OctenStreamError]:
    """The exception to raise after yielding an in-stream error event."""
    if event.error is None:
        return None
    return OctenStreamError(message=event.error.message, code=event.error.code)


def _safe_json(body: bytes) -> Any:
    try:
        return json.loads(body)
    except Exception:
        return None


def _http_error(response: "httpx.Response", body: bytes) -> Exception:
    """Map a non-2xx streaming response through the shared error helper."""
    text = body.decode("utf-8", errors="replace")
    return make_http_error(
        status_code=response.status_code,
        headers=response.headers,
        payload=_safe_json(body),
        raw_text=text,
        reason_phrase=response.reason_phrase,
        request_id=response.headers.get("x-request-id"),
    )


class Stream:
    """Synchronous SSE stream iterator

    Lazily iterates over Server-Sent Events from the chat endpoint.
    The underlying HTTP connection is opened on first iteration and
    closed automatically when iteration completes or an exception occurs.

    Completion is explicit: ``[DONE]`` or a finish event ends the stream, and a
    stream that simply stops raises :class:`OctenStreamError` rather than
    looking like a short answer. An in-stream ``error`` event is yielded first
    and then raised, so a caller that renders partial content still sees it.

    Example::

        stream = client.chat.create(model="openai/gpt-5.4", messages=[...], stream=True)
        for event in stream:
            if event.type == "content" and event.choices:
                print(event.choices[0].delta.content or "", end="", flush=True)

    Attributes:
        _http_client: Underlying httpx.Client instance
        _method: HTTP method
        _url: Request URL
        _kwargs: Additional httpx request kwargs
    """

    def __init__(self, http_client: "httpx.Client", method: str, url: str, **kwargs):
        self._http_client = http_client
        self._method = method
        self._url = url
        self._kwargs = kwargs

    def __iter__(self) -> Iterator["StreamEvent"]:
        """Iterate over stream events."""
        decoder = _SSEDecoder()
        try:
            with self._http_client.stream(
                self._method, self._url, **self._kwargs
            ) as response:
                if not response.is_success:
                    raise _http_error(response, response.read())

                for line in response.iter_lines():
                    event = decoder.feed_line(line)
                    if event is not None:
                        yield event
                        error = _stream_error(event)
                        if error is not None:
                            raise error
                    if decoder.saw_done:
                        break

                if not decoder.saw_done:
                    trailing = decoder.close()
                    if trailing is not None:
                        yield trailing
                        error = _stream_error(trailing)
                        if error is not None:
                            raise error
                    decoder.assert_complete()
        except httpx.TimeoutException as exc:
            raise OctenTimeoutError(message=f"Request timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise OctenConnectionError(message=f"HTTP error occurred: {exc}") from exc


class AsyncStream:
    """Asynchronous SSE stream iterator

    Async version of :class:`Stream`, with the same framing, completion and
    error contract. Use with ``async for``.

    Example::

        stream = await client.chat.create(model="openai/gpt-5.4", messages=[...], stream=True)
        async for event in stream:
            if event.type == "content" and event.choices:
                print(event.choices[0].delta.content or "", end="", flush=True)

    Attributes:
        _http_client: Underlying httpx.AsyncClient instance
        _method: HTTP method
        _url: Request URL
        _kwargs: Additional httpx request kwargs
    """

    def __init__(self, http_client: "httpx.AsyncClient", method: str, url: str, **kwargs):
        self._http_client = http_client
        self._method = method
        self._url = url
        self._kwargs = kwargs

    async def __aiter__(self):
        """Asynchronously iterate over stream events."""
        decoder = _SSEDecoder()
        try:
            async with self._http_client.stream(
                self._method, self._url, **self._kwargs
            ) as response:
                if not response.is_success:
                    raise _http_error(response, await response.aread())

                async for line in response.aiter_lines():
                    event = decoder.feed_line(line)
                    if event is not None:
                        yield event
                        error = _stream_error(event)
                        if error is not None:
                            raise error
                    if decoder.saw_done:
                        break

                if not decoder.saw_done:
                    trailing = decoder.close()
                    if trailing is not None:
                        yield trailing
                        error = _stream_error(trailing)
                        if error is not None:
                            raise error
                    decoder.assert_complete()
        except httpx.TimeoutException as exc:
            raise OctenTimeoutError(message=f"Request timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise OctenConnectionError(message=f"HTTP error occurred: {exc}") from exc
