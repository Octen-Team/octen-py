"""Test Octen client"""

import pytest
from octen import Octen
from octen.core.exceptions import OctenValidationError, OctenAuthenticationError


def test_client_initialization():
    """Test client initialization"""
    client = Octen(api_key="test-key")
    assert client is not None
    assert client.search is not None
    assert client.embedding is not None
    client.close()


def test_client_context_manager():
    """Test context manager"""
    with Octen(api_key="test-key") as client:
        assert client is not None


def test_client_no_api_key(monkeypatch):
    """Test exception when API key is missing and OCTEN_API_KEY env var unset"""
    monkeypatch.delenv("OCTEN_API_KEY", raising=False)
    with pytest.raises(OctenAuthenticationError, match="No API key provided"):
        Octen(api_key="")


def test_client_custom_config():
    """Test custom configuration"""
    client = Octen(
        api_key="test-key",
        base_url="https://custom.api.com",
        timeout=60.0,
        max_retries=5,
        http2=False,
    )
    assert client._http_client.base_url == "https://custom.api.com"
    assert client._http_client.timeout == 60.0
    assert client._http_client.max_retries == 5
    client.close()


def test_client_repr():
    """Test string representation"""
    client = Octen(api_key="test-key", base_url="https://api.octen.ai")
    repr_str = repr(client)
    assert "Octen" in repr_str
    assert "https://api.octen.ai" in repr_str
    client.close()



def test_retry_after_send_default_true():
    c = Octen(api_key="k")
    assert c._http_client._retry_handler.retry_after_send is True


def test_retry_after_send_passed_through():
    from octen import AsyncOcten

    sync = Octen(api_key="k", retry_after_send=False)
    assert sync._http_client._retry_handler.retry_after_send is False
    async_ = AsyncOcten(api_key="k", retry_after_send=False)
    assert async_._http_client._retry_handler.retry_after_send is False


def test_positional_args_unchanged():
    # All five pre-0.12 positional parameters keep their meaning; the new one is last.
    c = Octen("k", "https://api.octen.ai", 10.0, 3, False)
    assert c._http_client.api_key == "k"
    assert c._http_client.http2 is False
    assert c._http_client.max_retries == 3
    assert c._http_client._retry_handler.retry_after_send is True


def test_async_positional_args_unchanged():
    from octen import AsyncOcten

    c = AsyncOcten("k", "https://api.octen.ai", 10.0, 3, False)
    assert c._http_client.timeout == 10.0
    assert c._http_client.max_retries == 3
    assert c._http_client.http2 is False
    assert c._http_client._retry_handler.retry_after_send is True


def test_retry_after_send_is_keyword_only():
    from octen import AsyncOcten

    with pytest.raises(TypeError):
        Octen("k", "https://api.octen.ai", 10.0, 3, False, False)
    with pytest.raises(TypeError):
        AsyncOcten("k", "https://api.octen.ai", 10.0, 3, False, False)
