"""Provider-independent AI & Embedding interface (ready for Phase 2/3 RAG & clustering)."""
from __future__ import annotations

import hashlib
from typing import Protocol


class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class DeterministicMockEmbeddingProvider:
    """Zero-cost deterministic local embedding fallback for tests & demo mode."""

    def __init__(self, dimensions: int = 16) -> None:
        self.dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.lower().strip().encode("utf-8")).digest()
            vec = [round((digest[i % len(digest)] / 255.0) * 2 - 1, 4) for i in range(self.dimensions)]
            vectors.append(vec)
        return vectors
