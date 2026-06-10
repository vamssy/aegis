"""Embedders for reflection memory. HashEmbedder (default) needs no model
download: token-hashing bag-of-words gives genuine cosine similarity on shared
vocabulary, which is what setup fingerprints need. FastEmbedEmbedder
(uv sync --extra embed) upgrades to BAAI/bge-large-en-v1.5 — 1024 dims,
matching the vector(1024) column with no schema change."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

EMBEDDING_DIM = 1024
_TOKEN = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


class HashEmbedder:
    """Deterministic, dependency-free, vocabulary-overlap similarity."""

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * EMBEDDING_DIM
        tokens = _TOKEN.findall(text.lower())
        for token in tokens:
            digest = hashlib.sha256(token.encode()).digest()
            idx = int.from_bytes(digest[:4], "big") % EMBEDDING_DIM
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0:
            vec[0] = 1.0
            return vec
        return [v / norm for v in vec]


class FastEmbedEmbedder:
    """ONNX bge-large-en-v1.5 (1024-dim). Imported lazily; opt-in extra."""

    def __init__(self, model_name: str = "BAAI/bge-large-en-v1.5") -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name)

    def embed(self, text: str) -> list[float]:
        vector = next(iter(self._model.embed([text])))
        return [float(v) for v in vector]


def make_embedder(kind: str) -> Embedder:
    if kind == "fastembed":
        return FastEmbedEmbedder()
    return HashEmbedder()
