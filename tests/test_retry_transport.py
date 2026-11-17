"""retry_after_send against real sockets.

The other retry tests fake httpx. These run the real transport against a local
server that counts the requests it receives, so they prove which httpx errors
each failure really produces and how many requests reach the server.
"""

import asyncio
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from octen.core.async_http_client import AsyncHTTPClient
from octen import AsyncOcten, Octen
from octen.core.exceptions import OctenConnectionError, OctenTimeoutError
from octen.core.http_client import HTTPClient

pytestmark = pytest.mark.integration


class _Server:
    """Local HTTP server whose behaviour is chosen per test."""

    def __init__(self, mode):
        self.mode = mode
        self.hits = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                outer.hits += 1
                length = int(self.headers.get("content-length", 0))
                self.rfile.read(length)
                if outer.mode == "slow":
                    # Longer than the client's 0.3s timeout. Not time.sleep:
                    # the tests stub that out to skip the client's backoff.
                    threading.Event().wait(1.0)
                    return
                if outer.mode == "drop":
                    # Status line and part of the headers, then hang up.
                    self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Type: applica")
                    self.wfile.flush()
                    self.connection.shutdown(socket.SHUT_RDWR)
                    return
                if outer.mode == "503-then-200" and outer.hits == 1:
                    body = b'{"code": 503, "msg": "busy"}'
                    self.send_response(503)
                else:
                    body = b'{"code": 0, "msg": "ok", "request_id": "r1", "data": {}}'
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def server(request):
    s = _Server(request.param)
    yield s
    s.close()


@pytest.fixture(autouse=True)
def direct_to_localhost(monkeypatch):
    # httpx picks up the OS proxy (e.g. a macOS system proxy) but not its
    # local-address exceptions; a proxy in the path would answer for the
    # local server (502 for a closed port) and hide the transport errors.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    sleeps = []
    monkeypatch.setattr("octen.core.retry.time.sleep", lambda s: sleeps.append(s))

    async def fake_async_sleep(s):
        sleeps.append(s)

    monkeypatch.setattr("asyncio.sleep", fake_async_sleep)
    return sleeps


def _closed_port_url():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return "http://127.0.0.1:%d" % port


def _client(url, flag):
    return HTTPClient(
        base_url=url,
        api_key="k",
        timeout=0.3,
        max_retries=2,
        http2=False,
        retry_after_send=flag,
    )


def _async_client(url, flag):
    return AsyncHTTPClient(
        base_url=url,
        api_key="k",
        timeout=0.3,
        max_retries=2,
        http2=False,
        retry_after_send=flag,
    )


@pytest.mark.parametrize("server", ["slow"], indirect=True)
@pytest.mark.parametrize("flag,hits", [(True, 3), (False, 1)])
def test_read_timeout_after_send(server, flag, hits):
    with pytest.raises(OctenTimeoutError) as excinfo:
        _client(server.url, flag).request("POST", "/search", json={"query": "q"})
    assert excinfo.value.request_sent is True
    assert server.hits == hits


@pytest.mark.parametrize("server", ["drop"], indirect=True)
@pytest.mark.parametrize("flag,hits", [(True, 3), (False, 1)])
def test_connection_dropped_mid_response(server, flag, hits):
    with pytest.raises(OctenConnectionError) as excinfo:
        _client(server.url, flag).request("POST", "/search", json={"query": "q"})
    assert excinfo.value.request_sent is True
    assert server.hits == hits


@pytest.mark.parametrize("flag", [True, False])
def test_connection_refused_is_retried_either_way(no_backoff, flag):
    with pytest.raises(OctenConnectionError) as excinfo:
        _client(_closed_port_url(), flag).request("POST", "/search", json={"query": "q"})
    assert excinfo.value.request_sent is False
    assert len(no_backoff) == 2  # two backoff sleeps → three attempts


@pytest.mark.parametrize("server", ["503-then-200"], indirect=True)
@pytest.mark.parametrize("flag", [True, False])
def test_503_is_retried_either_way(server, flag):
    body = _client(server.url, flag).request("POST", "/search", json={"query": "q"})
    assert body["request_id"] == "r1"
    assert server.hits == 2


@pytest.mark.parametrize("server", ["slow"], indirect=True)
@pytest.mark.parametrize("flag,hits", [(True, 3), (False, 1)])
def test_async_read_timeout_after_send(server, flag, hits):
    async def run():
        c = _async_client(server.url, flag)
        try:
            with pytest.raises(OctenTimeoutError) as excinfo:
                await c.request("POST", "/search", json={"query": "q"})
            return excinfo.value
        finally:
            await c.close()

    err = asyncio.run(run())
    assert err.request_sent is True
    assert server.hits == hits


@pytest.mark.parametrize("server", ["drop"], indirect=True)
@pytest.mark.parametrize("flag,hits", [(True, 3), (False, 1)])
def test_async_connection_dropped_mid_response(server, flag, hits):
    async def run():
        c = _async_client(server.url, flag)
        try:
            with pytest.raises(OctenConnectionError) as excinfo:
                await c.request("POST", "/search", json={"query": "q"})
            return excinfo.value
        finally:
            await c.close()

    err = asyncio.run(run())
    assert err.request_sent is True
    assert server.hits == hits


# Through the public clients: the switch must survive Octen(...) -> resource -> HTTP layer.
@pytest.mark.parametrize("server", ["slow"], indirect=True)
@pytest.mark.parametrize("flag,hits", [(True, 3), (False, 1)])
def test_public_client_read_timeout_after_send(server, flag, hits):
    client = Octen(
        api_key="k",
        base_url=server.url,
        timeout=0.3,
        max_retries=2,
        http2=False,
        retry_after_send=flag,
    )
    try:
        with pytest.raises(OctenTimeoutError) as excinfo:
            client.search.search(query="q")
    finally:
        client.close()
    assert excinfo.value.request_sent is True
    assert server.hits == hits


@pytest.mark.parametrize("server", ["slow"], indirect=True)
@pytest.mark.parametrize("flag,hits", [(True, 3), (False, 1)])
def test_public_async_client_read_timeout_after_send(server, flag, hits):
    async def run():
        client = AsyncOcten(
            api_key="k",
            base_url=server.url,
            timeout=0.3,
            max_retries=2,
            http2=False,
            retry_after_send=flag,
        )
        try:
            with pytest.raises(OctenTimeoutError) as excinfo:
                await client.search.search(query="q")
            return excinfo.value
        finally:
            await client.close()

    err = asyncio.run(run())
    assert err.request_sent is True
    assert server.hits == hits
