"""Octen SDK resource modules"""

from .base import Resource
from .search import SearchResource
from .embedding import EmbeddingResource
from .vl_embedding import VLEmbeddingResource
from .chat import ChatResource
from .extract import ExtractResource

__all__ = [
    "Resource",
    "SearchResource",
    "EmbeddingResource",
    "VLEmbeddingResource",
    "ChatResource",
    "ExtractResource",
]
