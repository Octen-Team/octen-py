"""Test Search API"""

import pytest
from pydantic import ValidationError
from octen.models.search import (
    SearchRequest,
    SearchResponse,
    HighlightOptions,
    FullContentOptions,
)


def test_search_request_basic():
    """Test basic search request"""
    request = SearchRequest(query="test query")
    assert request.query == "test query"
    assert request.count == 5  # default value
    assert request.topic == "general"  # default value


def test_search_request_full():
    """Test complete search request"""
    request = SearchRequest(
        query="Python",
        topic="news",
        count=10,
        include_domains=["github.com"],
        exclude_domains=["pinterest.com"],
        time_range="week",
        include_images=True,
        include_videos=True,
        highlight=HighlightOptions(enable=True, max_tokens=300),
        full_content=FullContentOptions(enable=True, max_tokens=1000),
    )
    assert request.query == "Python"
    assert request.topic == "news"
    assert request.count == 10
    assert request.include_domains == ["github.com"]
    assert request.time_range == "week"
    assert request.include_images is True
    assert request.include_videos is True


def test_search_request_validation():
    """Test request validation"""
    # Query string too long
    with pytest.raises(ValidationError):
        SearchRequest(query="x" * 501)

    # Result count out of range
    with pytest.raises(ValidationError):
        SearchRequest(query="test", count=0)

    with pytest.raises(ValidationError):
        SearchRequest(query="test", count=101)

    # Invalid topic
    with pytest.raises(ValidationError):
        SearchRequest(query="test", topic="invalid")

    # Invalid time_range
    with pytest.raises(ValidationError):
        SearchRequest(query="test", time_range="decade")


def test_search_request_filter_constraints():
    """Test domain/text filter limits"""
    # Each filter entry is capped at 30 characters
    with pytest.raises(ValidationError):
        SearchRequest(query="test", include_domains=["x" * 31])

    # include_text / exclude_text allow at most 5 entries
    with pytest.raises(ValidationError):
        SearchRequest(query="test", include_text=["a", "b", "c", "d", "e", "f"])


def test_highlight_options():
    """Test highlight options"""
    options = HighlightOptions(enable=True, max_tokens=500)
    assert options.enable is True
    assert options.max_tokens == 500

    options_default = HighlightOptions()
    assert options_default.enable is True
    assert options_default.max_tokens == 512

    # max_tokens upper bound is 20000
    with pytest.raises(ValidationError):
        HighlightOptions(max_tokens=20001)


def test_full_content_options():
    """Test full content options"""
    options = FullContentOptions(enable=True, max_tokens=2000)
    assert options.enable is True
    assert options.max_tokens == 2000

    options_default = FullContentOptions()
    assert options_default.enable is False
    assert options_default.max_tokens == 2048

    # max_tokens lower bound is 100
    with pytest.raises(ValidationError):
        FullContentOptions(max_tokens=99)


def test_search_response():
    """Test search response"""
    response_data = {
        "code": 0,
        "msg": "success",
        "data": {
            "query": "test",
            "results": [
                {
                    "title": "Test Result",
                    "url": "https://example.com",
                    "highlight": "Test highlight",
                    "favicon": "https://example.com/favicon.ico",
                    "images": ["https://example.com/a.png"],
                }
            ],
        },
        "meta": {
            "usage": {"num_search_queries": 1, "full_content_tokens": 100},
            "latency": 500,
        },
    }

    response = SearchResponse(**response_data)
    assert response.code == 0
    assert response.msg == "success"
    assert len(response.results) == 1
    assert response.results[0]["title"] == "Test Result"
    assert response.results[0]["favicon"] == "https://example.com/favicon.ico"
    assert response.query == "test"
    assert response.usage["num_search_queries"] == 1
    assert response.latency == 500
