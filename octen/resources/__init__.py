"""Octen SDK resource modules"""

from .base import Resource
from .search import SearchResource
from .embedding import EmbeddingResource
from .chat import ChatResource
from .extract import ExtractResource

__all__ = [
    "Resource",
    "SearchResource",
    "EmbeddingResource",
    "ChatResource",
    "ExtractResource",
]
