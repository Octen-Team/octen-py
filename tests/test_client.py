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


def test_retry_on_timeout_default_true():
    c = Octen(api_key="k")
    assert c._http_client._retry_handler.retry_on_timeout is True


def test_retry_on_timeout_passed_through():
    from octen import AsyncOcten

    assert Octen(api_key="k", retry_on_timeout=False)._http_client._retry_handler.retry_on_timeout is False
    assert AsyncOcten(api_key="k", retry_on_timeout=False)._http_client._retry_handler.retry_on_timeout is False


def test_positional_args_unchanged():
    # Existing positional calls keep working and keep retrying timeouts.
    c = Octen("k")
    assert c._http_client.api_key == "k"
    assert c._http_client._retry_handler.retry_on_timeout is True
