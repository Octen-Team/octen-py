"""SSE streaming: framing, completion, in-stream errors and transport mapping.

Sync and async are parameterized against the same corpus so the two cannot
drift: the same bytes must produce the same events or the same exception.
"""

import json

import httpx
import pytest

from octen.core.exceptions import (
    OctenAPIError,
    OctenAuthenticationError,
    OctenConnectionError,
    OctenRateLimitError,
    OctenStreamError,
    OctenTimeoutError,
)
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.http_client import HTTPClient
from octen.core.streaming import AsyncStream, Stream

DONE = "data: [DONE]"
FINISH = 'data: {"type":"finish","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}'


def content(text):
    return 'data: ' + json.dumps(
        {"type": "content", "choices": [{"index": 0, "delta": {"content": text}}]}
    )


class FakeResponse:
    """Stands in for an httpx streaming response."""

    def __init__(self, lines, status_code=200, headers=None, body=b"", raise_on_line=None):
        self._lines = lines
        self.status_code = status_code
        self.headers = httpx.Headers(headers or {})
        self.reason_phrase = httpx.codes.get_reason_phrase(status_code)
        self._body = body
        self._raise_on_line = raise_on_line

    @property
    def is_success(self):
        return 200 <= self.status_code < 300

    def read(self):
        return self._body

    async def aread(self):
        return self._body

    def iter_lines(self):
        for index, line in enumerate(self._lines):
            if self._raise_on_line == index:
                raise self._raise_error()
            yield line
        if self._raise_on_line == len(self._lines):
            raise self._raise_error()

    async def aiter_lines(self):
        for line in self.iter_lines():
            yield line

    def _raise_error(self):
        return self._raise_on_line_error

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeTransportError(FakeResponse):
    """A response whose line iteration raises a given httpx error."""

    def __init__(self, error, **kwargs):
        super().__init__(kwargs.pop("lines", []), **kwargs)
        self._error = error
        self._raise_on_line = 0

    def _raise_error(self):
        return self._error


class FakeClient:
    def __init__(self, response):
        self._response = response

    def stream(self, *args, **kwargs):
        return self._response


def sync_events(lines, **kwargs):
    response = kwargs.pop("response", None) or FakeResponse(lines, **kwargs)
    stream = Stream(http_client=FakeClient(response), method="POST", url="/v1/chat/completions")
    return list(stream)


async def async_events(lines, **kwargs):
    response = kwargs.pop("response", None) or FakeResponse(lines, **kwargs)
    stream = AsyncStream(
        http_client=FakeClient(response), method="POST", url="/v1/chat/completions"
    )
    return [event async for event in stream]


class TestFraming:
    def test_data_without_a_space_is_parsed(self):
        events = sync_events(['data:{"type":"content"}', "", DONE, ""])
        assert [e.type for e in events] == ["content"]

    @pytest.mark.asyncio
    async def test_async_data_without_a_space_is_parsed(self):
        events = await async_events(['data:{"type":"content"}', "", DONE, ""])
        assert [e.type for e in events] == ["content"]

    def test_multiple_data_lines_in_one_event_are_joined(self):
        events = sync_events(['data: {"type":', 'data: "content"}', "", DONE, ""])
        assert [e.type for e in events] == ["content"]

    @pytest.mark.asyncio
    async def test_async_multiple_data_lines_in_one_event_are_joined(self):
        events = await async_events(['data: {"type":', 'data: "content"}', "", DONE, ""])
        assert [e.type for e in events] == ["content"]

    def test_comment_lines_are_skipped(self):
        events = sync_events([": keepalive", "", content("hi"), "", DONE, ""])
        assert len(events) == 1

    def test_unknown_sse_fields_are_ignored(self):
        events = sync_events(["event: message", "id: 7", content("hi"), "", DONE, ""])
        assert len(events) == 1

    def test_a_trailing_event_without_a_blank_line_is_flushed(self):
        events = sync_events([content("a"), "", FINISH])
        assert len(events) == 2


class TestCompletion:
    def test_nothing_is_yielded_after_done(self):
        events = sync_events([DONE, "", content("late"), ""])
        assert events == []

    @pytest.mark.asyncio
    async def test_async_nothing_is_yielded_after_done(self):
        events = await async_events([DONE, "", content("late"), ""])
        assert events == []

    def test_a_typed_finish_then_eof_is_complete(self):
        events = sync_events([FINISH, ""])
        assert [e.type for e in events] == ["finish"]

    def test_an_openai_finish_reason_then_eof_is_complete(self):
        line = 'data: ' + json.dumps(
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
        )
        assert len(sync_events([line, ""])) == 1

    def test_a_usage_event_after_finish_is_still_yielded(self):
        usage = 'data: {"type":"usage","meta":{"usage":{"total_tokens":3}}}'
        events = sync_events([FINISH, "", usage, "", DONE, ""])
        assert [e.type for e in events] == ["finish", "usage"]

    def test_eof_after_content_without_a_terminator_raises(self):
        with pytest.raises(OctenStreamError, match="complete"):
            sync_events([content("half"), ""])

    @pytest.mark.asyncio
    async def test_async_eof_after_content_without_a_terminator_raises(self):
        with pytest.raises(OctenStreamError, match="complete"):
            await async_events([content("half"), ""])

    def test_an_empty_stream_raises(self):
        with pytest.raises(OctenStreamError):
            sync_events([])

    def test_content_is_yielded_before_the_truncation_error(self):
        stream = Stream(
            http_client=FakeClient(FakeResponse([content("half"), ""])),
            method="POST",
            url="/v1/chat/completions",
        )
        iterator = iter(stream)
        assert next(iterator).type == "content"
        with pytest.raises(OctenStreamError):
            next(iterator)


class TestMalformedEvents:
    def test_malformed_json_raises_instead_of_being_skipped(self):
        with pytest.raises(OctenStreamError):
            sync_events(["data: {bad}", "", DONE, ""])

    @pytest.mark.asyncio
    async def test_async_malformed_json_raises(self):
        with pytest.raises(OctenStreamError):
            await async_events(["data: {bad}", "", DONE, ""])

    def test_an_event_that_fails_the_model_raises(self):
        # `choices` must be a list of objects; a string cannot build StreamChoice.
        with pytest.raises(OctenStreamError):
            sync_events(['data: {"choices":"nope"}', "", DONE, ""])

    def test_an_empty_data_payload_is_ignored(self):
        events = sync_events(["data:", "", content("hi"), "", DONE, ""])
        assert len(events) == 1


class TestInStreamError:
    ERROR_LINE = 'data: {"type":"error","error":{"message":"quota exceeded","code":42}}'

    def test_the_error_event_is_yielded_then_raised(self):
        stream = Stream(
            http_client=FakeClient(FakeResponse([content("partial"), "", self.ERROR_LINE, ""])),
            method="POST",
            url="/v1/chat/completions",
        )
        iterator = iter(stream)
        assert next(iterator).type == "content"
        assert next(iterator).type == "error"
        with pytest.raises(OctenStreamError) as excinfo:
            next(iterator)
        assert "quota exceeded" in str(excinfo.value)
        assert excinfo.value.code == 42

    @pytest.mark.asyncio
    async def test_async_error_ordering_matches_sync(self):
        stream = AsyncStream(
            http_client=FakeClient(FakeResponse([content("partial"), "", self.ERROR_LINE, ""])),
            method="POST",
            url="/v1/chat/completions",
        )
        iterator = stream.__aiter__()
        assert (await iterator.__anext__()).type == "content"
        assert (await iterator.__anext__()).type == "error"
        with pytest.raises(OctenStreamError):
            await iterator.__anext__()


class TestHttpStatusMapping:
    def error_response(self, status_code, body, headers=None):
        return FakeResponse(
            [], status_code=status_code, headers=headers, body=body
        )

    def test_401_is_an_authentication_error(self):
        with pytest.raises(OctenAuthenticationError) as excinfo:
            sync_events([], response=self.error_response(401, b'{"msg":"bad key"}'))
        assert excinfo.value.message == "bad key"

    @pytest.mark.asyncio
    async def test_async_401_is_an_authentication_error(self):
        with pytest.raises(OctenAuthenticationError):
            await async_events([], response=self.error_response(401, b'{"msg":"bad key"}'))

    def test_429_delta_seconds(self):
        with pytest.raises(OctenRateLimitError) as excinfo:
            sync_events(
                [],
                response=self.error_response(
                    429, b'{"msg":"slow"}', headers={"retry-after": "2"}
                ),
            )
        assert excinfo.value.retry_after == 2.0

    def test_429_http_date_does_not_leak_valueerror(self):
        with pytest.raises(OctenRateLimitError) as excinfo:
            sync_events(
                [],
                response=self.error_response(
                    429,
                    b'{"msg":"slow"}',
                    headers={"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"},
                ),
            )
        assert excinfo.value.retry_after is not None

    def test_429_invalid_header_does_not_leak_valueerror(self):
        with pytest.raises(OctenRateLimitError) as excinfo:
            sync_events(
                [],
                response=self.error_response(
                    429, b'{"msg":"slow"}', headers={"retry-after": "whenever"}
                ),
            )
        assert excinfo.value.retry_after is None

    def test_a_nested_error_object_is_read(self):
        with pytest.raises(OctenAPIError) as excinfo:
            sync_events([], response=self.error_response(400, b'{"error":{"message":"nested"}}'))
        assert excinfo.value.message == "nested"

    def test_a_plain_text_5xx_body_is_kept(self):
        with pytest.raises(OctenAPIError) as excinfo:
            sync_events([], response=self.error_response(502, b"gateway exploded"))
        assert excinfo.value.message == "gateway exploded"

    def test_the_request_id_is_carried(self):
        with pytest.raises(OctenAPIError) as excinfo:
            sync_events(
                [],
                response=self.error_response(
                    400, b'{"msg":"no"}', headers={"x-request-id": "req-9"}
                ),
            )
        assert excinfo.value.request_id == "req-9"

    @pytest.mark.parametrize(
        "status_code,body,headers",
        [
            (401, b'{"msg":"bad key"}', None),
            (429, b'{"msg":"slow"}', {"retry-after": "3"}),
            (429, b'{"msg":"slow"}', {"retry-after": "whenever"}),
            (400, b'{"error":{"message":"nested"}}', None),
            (502, b"gateway exploded", None),
        ],
    )
    @pytest.mark.asyncio
    async def test_sync_async_parity(self, status_code, body, headers):
        def capture(run):
            try:
                run()
            except Exception as exc:  # noqa: BLE001 — comparing families
                return exc
            return None

        sync_err = capture(
            lambda: sync_events([], response=self.error_response(status_code, body, headers))
        )
        try:
            await async_events([], response=self.error_response(status_code, body, headers))
            async_err = None
        except Exception as exc:  # noqa: BLE001
            async_err = exc

        assert type(sync_err) is type(async_err)
        assert sync_err.message == async_err.message
        assert getattr(sync_err, "retry_after", None) == getattr(async_err, "retry_after", None)


class TestTransportMapping:
    def test_read_timeout_becomes_octen_timeout_error(self):
        response = FakeTransportError(httpx.ReadTimeout("read timed out"))
        with pytest.raises(OctenTimeoutError) as excinfo:
            sync_events([], response=response)
        assert isinstance(excinfo.value.__cause__, httpx.ReadTimeout)

    def test_remote_protocol_error_becomes_connection_error(self):
        response = FakeTransportError(httpx.RemoteProtocolError("peer closed"))
        with pytest.raises(OctenConnectionError) as excinfo:
            sync_events([], response=response)
        assert isinstance(excinfo.value.__cause__, httpx.RemoteProtocolError)

    def test_any_other_http_error_becomes_connection_error(self):
        response = FakeTransportError(httpx.ConnectError("no route"))
        with pytest.raises(OctenConnectionError):
            sync_events([], response=response)

    @pytest.mark.asyncio
    async def test_async_read_timeout_becomes_octen_timeout_error(self):
        response = FakeTransportError(httpx.ReadTimeout("read timed out"))
        with pytest.raises(OctenTimeoutError):
            await async_events([], response=response)

    @pytest.mark.asyncio
    async def test_async_remote_protocol_error_becomes_connection_error(self):
        response = FakeTransportError(httpx.RemoteProtocolError("peer closed"))
        with pytest.raises(OctenConnectionError):
            await async_events([], response=response)


class CountingClient(FakeClient):
    def __init__(self, response):
        super().__init__(response)
        self.opened = 0

    def stream(self, *args, **kwargs):
        self.opened += 1
        return self._response


# Streams are never retried and are not classified: request_sent stays None
# (treated as possibly sent), even for failures that httpx knows happened pre-send.
STREAM_ERRORS = [
    (lambda: httpx.ReadTimeout("read"), OctenTimeoutError),
    (lambda: httpx.ConnectTimeout("connect"), OctenTimeoutError),
    (lambda: httpx.ConnectError("refused"), OctenConnectionError),
    (lambda: httpx.RemoteProtocolError("peer closed"), OctenConnectionError),
]


class TestStreamRequestSent:
    @pytest.mark.parametrize("exc_factory,octen_cls", STREAM_ERRORS)
    def test_stream_failure_is_unclassified_and_not_retried(self, exc_factory, octen_cls):
        client = CountingClient(FakeTransportError(exc_factory()))
        http = HTTPClient(
            base_url="https://api.octen.ai", api_key="k", max_retries=2, retry_after_send=False
        )
        http._get_client = lambda: client
        with pytest.raises(octen_cls) as excinfo:
            list(http.stream_request("POST", "/v1/chat/completions", json={}))
        assert excinfo.value.request_sent is None
        assert client.opened == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("exc_factory,octen_cls", STREAM_ERRORS)
    async def test_async_stream_failure_is_unclassified_and_not_retried(
        self, exc_factory, octen_cls
    ):
        client = CountingClient(FakeTransportError(exc_factory()))
        http = AsyncHTTPClient(
            base_url="https://api.octen.ai", api_key="k", max_retries=2, retry_after_send=False
        )
        await http._client.aclose()
        http._client = client
        with pytest.raises(octen_cls) as excinfo:
            _ = [e async for e in http.stream_request("POST", "/v1/chat/completions", json={})]
        assert excinfo.value.request_sent is None
        assert client.opened == 1


class TestSyncAsyncEventParity:
    CORPUS = [
        ['data:{"type":"content"}', "", DONE, ""],
        ['data: {"type":', 'data: "content"}', "", DONE, ""],
        [content("a"), "", content("b"), "", FINISH, "", DONE, ""],
        [FINISH, ""],
        [DONE, ""],
        [": ping", "", content("a"), "", DONE, ""],
    ]

    @pytest.mark.parametrize("lines", CORPUS)
    @pytest.mark.asyncio
    async def test_same_events_either_way(self, lines):
        sync_result = [e.model_dump() for e in sync_events(list(lines))]
        async_result = [e.model_dump() for e in await async_events(list(lines))]
        assert sync_result == async_result

    FAILING_CORPUS = [
        ["data: {bad}", "", DONE, ""],
        [content("half"), ""],
        [],
        ['data: {"choices":"nope"}', "", DONE, ""],
    ]

    @pytest.mark.parametrize("lines", FAILING_CORPUS)
    @pytest.mark.asyncio
    async def test_same_exception_either_way(self, lines):
        with pytest.raises(OctenStreamError) as sync_info:
            sync_events(list(lines))
        with pytest.raises(OctenStreamError) as async_info:
            await async_events(list(lines))
        assert type(sync_info.value) is type(async_info.value)


class TestAsyncTrailingFlush:
    """The async path must flush and validate a trailing event like the sync one."""

    @pytest.mark.asyncio
    async def test_a_trailing_event_without_a_blank_line_is_flushed(self):
        events = await async_events([content("a"), "", FINISH])
        assert [e.type for e in events] == ["content", "finish"]

    @pytest.mark.asyncio
    async def test_a_trailing_error_event_is_yielded_then_raised(self):
        error_line = 'data: {"type":"error","error":{"message":"boom","code":9}}'
        stream = AsyncStream(
            http_client=FakeClient(FakeResponse([error_line])),
            method="POST",
            url="/v1/chat/completions",
        )
        iterator = stream.__aiter__()
        assert (await iterator.__anext__()).type == "error"
        with pytest.raises(OctenStreamError) as excinfo:
            await iterator.__anext__()
        assert excinfo.value.code == 9

    def test_a_trailing_error_event_is_yielded_then_raised_sync(self):
        error_line = 'data: {"type":"error","error":{"message":"boom","code":9}}'
        stream = Stream(
            http_client=FakeClient(FakeResponse([error_line])),
            method="POST",
            url="/v1/chat/completions",
        )
        iterator = iter(stream)
        assert next(iterator).type == "error"
        with pytest.raises(OctenStreamError):
            next(iterator)

    def test_lines_after_done_are_not_decoded(self):
        # feed_line short-circuits once DONE was seen, so a malformed line
        # after the sentinel cannot raise.
        assert sync_events([DONE, "", "data: {bad}", ""]) == []
