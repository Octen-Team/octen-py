"""Test Embedding API"""

import pytest
from pydantic import ValidationError
from octen.models.embedding import EmbeddingRequest, EmbeddingResponse


def test_embedding_request_single_input():
    """A single string is accepted and normalized to a one-element list."""
    request = EmbeddingRequest(input="Hello, world!")
    assert request.input == ["Hello, world!"]
    assert "truncation" not in request.model_dump(exclude_none=True)


def test_embedding_request_refuses_removed_truncation():
    with pytest.raises(ValidationError, match="truncation"):
        EmbeddingRequest(input="x", truncation=False)


def test_embedding_request_refuses_truncation_in_any_mapping():
    from collections import UserDict

    with pytest.raises(ValidationError, match="truncation"):
        EmbeddingRequest.model_validate(UserDict(input=["x"], truncation=False))


def test_embedding_request_batch_input():
    """Test batch input"""
    texts = ["text 1", "text 2", "text 3"]
    request = EmbeddingRequest(input=texts)
    assert request.input == texts
    assert len(request.input) == 3


def test_embedding_request_with_options():
    """Test request with options"""
    request = EmbeddingRequest(
        input="test",
        model="octen-embedding-4b",
        dimension=768,
        input_type="query",
    )
    assert request.model == "octen-embedding-4b"
    assert request.dimension == 768
    assert request.input_type == "query"


def test_create_takes_no_truncation_and_a_keyword_only_timeout():
    """truncation is not in the API reference; a sixth positional argument must not become the timeout."""
    from octen import Octen

    with Octen(api_key="octen-test-key") as client:
        with pytest.raises(TypeError):
            client.embedding.create(input="x", truncation=False)
        with pytest.raises(TypeError):
            client.embedding.create("x", None, None, None, False)


def test_embedding_request_validation():
    """Test request validation"""
    # Invalid model
    with pytest.raises(ValidationError):
        EmbeddingRequest(input="test", model="invalid-model")

    # Invalid input type
    with pytest.raises(ValidationError):
        EmbeddingRequest(input="test", input_type="invalid")

    # Invalid dimension
    with pytest.raises(ValidationError):
        EmbeddingRequest(input="test", dimension=0)


def test_embedding_response():
    """Test embedding response"""
    response_data = {
        "code": 0,
        "msg": "success",
        "data": {
            "model": "octen-embedding-4b",
            "results": [
                {"index": 0, "embedding": [0.1, 0.2, 0.3, 0.4, 0.5]},
                {"index": 1, "embedding": [0.6, 0.7, 0.8, 0.9, 1.0]},
            ],
        },
        "meta": {
            "usage": {"total_tokens": 50},
        },
    }

    response = EmbeddingResponse(**response_data)
    assert response.code == 0
    assert response.msg == "success"
    assert response.model == "octen-embedding-4b"
    assert len(response.results) == 2


def test_embedding_response_get_embeddings():
    """Test getting embedding vectors"""
    response_data = {
        "code": 0,
        "msg": "success",
        "data": {
            "results": [
                {"index": 0, "embedding": [0.1, 0.2, 0.3]},
                {"index": 1, "embedding": [0.4, 0.5, 0.6]},
            ],
        },
        "meta": {},
    }

    response = EmbeddingResponse(**response_data)
    embeddings = response.get_embeddings()

    assert len(embeddings) == 2
    assert embeddings[0] == [0.1, 0.2, 0.3]
    assert embeddings[1] == [0.4, 0.5, 0.6]


def test_embedding_response_get_first_embedding():
    """Test get first embedding vector"""
    response_data = {
        "code": 0,
        "msg": "success",
        "data": {
            "results": [
                {"index": 0, "embedding": [0.1, 0.2, 0.3]},
            ],
        },
        "meta": {},
    }

    response = EmbeddingResponse(**response_data)
    first_embedding = response.get_first_embedding()

    assert first_embedding == [0.1, 0.2, 0.3]


def test_embedding_response_empty():
    """Test empty response"""
    response_data = {
        "code": 0,
        "msg": "success",
        "data": {"results": []},
        "meta": {},
    }

    response = EmbeddingResponse(**response_data)
    assert response.get_embeddings() == []
    assert response.get_first_embedding() is None


class TestEmbeddingInputNormalization:
    """The public API keeps the string convenience; the wire is always a list."""

    def test_a_string_becomes_a_single_element_list(self):
        assert EmbeddingRequest(input="hello").input == ["hello"]

    def test_a_list_is_left_alone(self):
        assert EmbeddingRequest(input=["a", "b"]).input == ["a", "b"]

    def test_the_serialized_body_is_always_a_list(self):
        payload = EmbeddingRequest(input="hello").model_dump(exclude_none=True)
        assert payload["input"] == ["hello"]

    @pytest.mark.parametrize("value", ["", "   ", "\t\n"])
    def test_an_empty_or_blank_string_is_rejected(self, value):
        with pytest.raises(ValidationError):
            EmbeddingRequest(input=value)

    def test_an_empty_batch_is_rejected(self):
        with pytest.raises(ValidationError):
            EmbeddingRequest(input=[])

    @pytest.mark.parametrize("value", [["ok", ""], ["  "], [""], ["ok", "   "]])
    def test_a_batch_with_a_blank_element_is_rejected(self, value):
        with pytest.raises(ValidationError):
            EmbeddingRequest(input=value)

    def test_surrounding_whitespace_in_a_real_value_is_preserved(self):
        # Blank is a mistake; whitespace inside a real input is the caller's.
        assert EmbeddingRequest(input=" hello ").input == [" hello "]


class TestEmbeddingResourceInput:
    def test_create_sends_a_list_for_a_string_input(self):
        from unittest.mock import MagicMock
        from octen import Octen
        from octen.core.http_client import HTTPClient

        http = MagicMock(spec=HTTPClient)
        http.request.return_value = {
            "code": 0,
            "msg": "success",
            "data": {"results": [{"index": 0, "embedding": [0.1]}]},
            "meta": {},
        }
        with Octen(api_key="octen-test-key") as client:
            client._http_client = http
            client.embedding._client = http
            client.embedding.create(input="hello")
            assert http.request.call_args.kwargs["json"]["input"] == ["hello"]

    def test_empty_input_fails_before_the_request(self):
        from unittest.mock import MagicMock
        from octen import Octen
        from octen.core.exceptions import OctenValidationError
        from octen.core.http_client import HTTPClient

        http = MagicMock(spec=HTTPClient)
        with Octen(api_key="octen-test-key") as client:
            client._http_client = http
            client.embedding._client = http
            for value in ("", "   ", [], ["ok", ""]):
                with pytest.raises(OctenValidationError):
                    client.embedding.create(input=value)
            http.request.assert_not_called()
