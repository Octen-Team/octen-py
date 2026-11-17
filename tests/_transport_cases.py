"""httpx failure -> (Octen error, request_sent), shared by the sync and async tests.

Source: spec §5.9 — connect / pool failures were not sent; anything else counts as sent.
"""

import httpx

from octen.core.exceptions import OctenConnectionError, OctenTimeoutError

TRANSPORT_CASES = [
    (lambda: httpx.ConnectTimeout("connect"), OctenTimeoutError, False),
    (lambda: httpx.PoolTimeout("pool"), OctenTimeoutError, False),
    (lambda: httpx.ReadTimeout("read"), OctenTimeoutError, True),
    (lambda: httpx.WriteTimeout("write"), OctenTimeoutError, True),
    (lambda: httpx.ConnectError("refused"), OctenConnectionError, False),
    (lambda: httpx.ReadError("reset"), OctenConnectionError, True),
    (lambda: httpx.WriteError("broken pipe"), OctenConnectionError, True),
    (lambda: httpx.RemoteProtocolError("peer closed"), OctenConnectionError, True),
    (lambda: httpx.LocalProtocolError("bad frame"), OctenConnectionError, True),
    (lambda: httpx.ProxyError("proxy refused"), OctenConnectionError, True),
    (lambda: httpx.UnsupportedProtocol("no scheme"), OctenConnectionError, True),
    (lambda: httpx.TransportError("generic"), OctenConnectionError, True),
]
