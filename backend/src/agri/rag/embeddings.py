"""Embedding providers: Gemini (real) or a deterministic hashing model (offline tests/demos only)."""
from __future__ import annotations

import hashlib
import math
import re

from langchain_core.embeddings import Embeddings

from agri.config import get_settings

_TOKEN = re.compile(r"[\wঀ-৿]+", re.U)


class HashEmbeddings(Embeddings):
    """Bag-of-words feature hashing into `dim` dims. No semantic understanding - lexical overlap only."""

    def __init__(self, dim: int = 384):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for tok in _TOKEN.findall(text.lower()):
            h = int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=8).digest(), "big")
            v[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


def get_embeddings() -> Embeddings:
    s = get_settings()
    if s.embedding_provider == "hash":
        return HashEmbeddings()
    if not s.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set (or set EMBEDDING_PROVIDER=hash for offline tests)")
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    return GoogleGenerativeAIEmbeddings(model=s.gemini_embedding_model, google_api_key=s.google_api_key)
