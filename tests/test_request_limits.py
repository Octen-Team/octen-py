"""Bounds from the public API reference of 2026-12-14: a 1000-character query
for Search, Premier Search and Broad Search, and up to 30 Image Search results.
The live API accepted each bound and rejected one more on that date."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from octen import AsyncOcten, Octen
from octen.core.async_http_client import AsyncHTTPClient
from octen.core.exceptions import OctenValidationError
from octen.core.http_client import HTTPClient


class _Sent(Exception):
    """Raised by the mocked transport once the request body is captured."""


def _query(n):
    return {"query": "x" * n}


def _count(n):
    return {"query": "q", "count": n}


# (resource, method, call kwargs, expected body subset, bound)
CASES = [
    ("search", "search", _query, _query, 1000),
    ("search", "search_premier", _query, _query, 1000),
    ("search", "broad_search", _query, _query, 1000),
    ("image_search", "search", _count, lambda n: {"count": n}, 30),
]
IDS = ["search", "search_premier", "broad_search", "image_search"]


def _sync(resource):
    client = Octen(api_key="test-key")
    http = MagicMock(spec=HTTPClient)
    http.request.side_effect = _Sent
    getattr(client, resource)._client = http
    return client, http


def _async(resource):
    client = AsyncOcten(api_key="test-key")
    http = MagicMock(spec=AsyncHTTPClient)
    http.request = AsyncMock(side_effect=_Sent)
    getattr(client, resource)._client = http
    return client, http


@pytest.mark.parametrize("resource,method,args,sent,limit", CASES, ids=IDS)
def test_upper_bound_is_sent(resource, method, args, sent, limit):
    client, http = _sync(resource)
    with pytest.raises(_Sent):
        getattr(getattr(client, resource), method)(**args(limit))
    body = http.request.call_args.kwargs["json"]
    assert {k: body.get(k) for k in sent(limit)} == sent(limit)


@pytest.mark.parametrize("resource,method,args,sent,limit", CASES, ids=IDS)
def test_one_past_the_bound_is_refused_before_sending(resource, method, args, sent, limit):
    client, http = _sync(resource)
    with pytest.raises(OctenValidationError):
        getattr(getattr(client, resource), method)(**args(limit + 1))
    http.request.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("resource,method,args,sent,limit", CASES, ids=IDS)
async def test_async_upper_bound_is_sent(resource, method, args, sent, limit):
    client, http = _async(resource)
    with pytest.raises(_Sent):
        await getattr(getattr(client, resource), method)(**args(limit))
    body = http.request.call_args.kwargs["json"]
    assert {k: body.get(k) for k in sent(limit)} == sent(limit)


@pytest.mark.asyncio
@pytest.mark.parametrize("resource,method,args,sent,limit", CASES, ids=IDS)
async def test_async_one_past_the_bound_is_refused_before_sending(
    resource, method, args, sent, limit
):
    client, http = _async(resource)
    with pytest.raises(OctenValidationError):
        await getattr(getattr(client, resource), method)(**args(limit + 1))
    http.request.assert_not_called()
