"""Interchangeable Embedding Provider Architecture & Incremental Batch Pipeline."""
from __future__ import annotations

import hashlib
import math
import re
import time
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.services.normalization import canonicalize_for_hash
from app.services.storage import SignalStore

_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "have", "after", "very",
    "just", "into", "when", "they", "them", "been", "were", "also", "about", "your",
    "more", "than", "then", "will", "would", "could", "should", "really", "makes",
}


class EmbeddingAdapter(Protocol):
    provider_name: str
    model_name: str
    model_version: str
    dimensions: int

    def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if len(vec_a) != len(vec_b) or not vec_a:
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(max(-1.0, min(1.0, dot / (norm_a * norm_b))), 4)


class LocalNGramEmbeddingAdapter:
    """Zero-cost local signed feature-hashing semantic vectorizer.

    Combines stemmed-like word unigrams, word bigrams, and character 4-grams into an
    L2-normalized 128-dimensional dense vector so thematically related consumer
    observations cluster meaningfully without paid API keys or heavy GPU models.
    """

    provider_name = "local_tfidf"
    model_name = "cuepoint-local-ngram-v1"
    model_version = "1.0.0"

    def __init__(self, dimensions: int = 128) -> None:
        self.dimensions = dimensions

    def _features(self, text: str) -> list[tuple[str, float]]:
        clean = canonicalize_for_hash(text)
        tokens = [t for t in re.findall(r"[a-z0-9]{2,}", clean) if t not in _STOPWORDS]
        feats: list[tuple[str, float]] = []

        # Word unigrams + light suffix normalization
        norm_tokens: list[str] = []
        for tok in tokens:
            stem = tok[:-3] if len(tok) > 5 and tok.endswith("ing") else (tok[:-1] if len(tok) > 4 and tok.endswith("s") else tok)
            norm_tokens.append(stem)
            feats.append((f"w:{stem}", 2.0))

        # Word bigrams
        for i in range(len(norm_tokens) - 1):
            feats.append((f"b:{norm_tokens[i]}_{norm_tokens[i+1]}", 1.5))

        # Character 4-grams for morphological similarity (e.g. sticky/stickiness, pill/pilling)
        for tok in norm_tokens:
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    feats.append((f"c:{tok[i:i+4]}", 0.5))

        return feats

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dimensions
            for feat, weight in self._features(text):
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                bucket = int.from_bytes(digest[:4], "little") % self.dimensions
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[bucket] += sign * weight
            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0:
                vec = [round(v / norm, 5) for v in vec]
            vectors.append(vec)
        return vectors


class OpenAIEmbeddingAdapter:
    """Optional OpenAI embedding adapter with retry/backoff when OPENAI_API_KEY is set."""

    provider_name = "openai"
    model_version = "2024-01"
    dimensions = 1536

    def __init__(self, api_key: str, model_name: str = "text-embedding-3-small", http_client: httpx.Client | None = None) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self._client = http_client

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAIEmbeddingAdapter.")
        close_after = self._client is None
        client = self._client or httpx.Client(timeout=30)
        try:
            for attempt in range(3):
                resp = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.model_name, "input": texts},
                )
                if resp.status_code == 429 and attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                data = sorted(resp.json()["data"], key=lambda item: item["index"])
                return [item["embedding"] for item in data]
            raise RuntimeError("OpenAI embedding request exhausted retries.")
        finally:
            if close_after:
                client.close()


def get_embedding_adapter() -> EmbeddingAdapter:
    settings = get_settings()
    if settings.ai_embedding_provider == "openai" and settings.openai_api_key:
        return OpenAIEmbeddingAdapter(
            api_key=settings.openai_api_key,
            model_name=settings.ai_embedding_model,
        )
    return LocalNGramEmbeddingAdapter(dimensions=128)


def run_embedding_pipeline(
    *,
    store: SignalStore,
    tenant_id: str,
    adapter: EmbeddingAdapter | None = None,
    batch_size: int = 32,
    semantic_dup_threshold: float | None = None,
) -> dict[str, object]:
    """Incrementally embed tenant observations and surface semantic near-duplicate candidates."""
    settings = get_settings()
    embedder = adapter or get_embedding_adapter()
    sem_threshold = (
        semantic_dup_threshold
        if semantic_dup_threshold is not None
        else settings.embedding_similarity_threshold
    )

    job = store.create_job(
        tenant_id=tenant_id,
        job_type="embedding_batch",
        source_type=embedder.provider_name,
        status="running",
        metadata={
            "provider": embedder.provider_name,
            "model_name": embedder.model_name,
            "model_version": embedder.model_version,
        },
    )

    observations = store.list_observations(tenant_id, limit=500)
    existing_embeddings = store.list_embeddings(tenant_id, model_name=embedder.model_name)
    embedded_obs_ids = {
        e["observation_id"]
        for e in existing_embeddings
        if e["model_version"] == embedder.model_version
    }

    pending = [o for o in observations if o["id"] not in embedded_obs_ids]
    newly_embedded = 0

    try:
        for i in range(0, len(pending), batch_size):
            chunk = pending[i : i + batch_size]
            vectors = embedder.embed_batch([o["normalized_content"] for o in chunk])
            for obs, vec in zip(chunk, vectors):
                store.upsert_embedding(
                    tenant_id=tenant_id,
                    observation_id=obs["id"],
                    provider=embedder.provider_name,
                    model_name=embedder.model_name,
                    model_version=embedder.model_version,
                    vector=vec,
                )
                newly_embedded += 1

        # Semantic near-duplicate discovery across current embeddings
        all_embeds = store.list_embeddings(tenant_id, model_name=embedder.model_name)
        semantic_candidates = 0
        for idx_a in range(len(all_embeds)):
            for idx_b in range(idx_a + 1, len(all_embeds)):
                sim = cosine_similarity(all_embeds[idx_a]["vector"], all_embeds[idx_b]["vector"])
                if sim >= sem_threshold:
                    store.record_duplicate_candidate(
                        tenant_id=tenant_id,
                        source_observation_id=all_embeds[idx_a]["observation_id"],
                        candidate_observation_id=all_embeds[idx_b]["observation_id"],
                        match_type="semantic",
                        similarity_score=sim,
                        threshold_used=sem_threshold,
                    )
                    semantic_candidates += 1

        store.finish_job(
            tenant_id=tenant_id,
            job_id=job["id"],
            status="completed",
            retrieved_count=len(observations),
            imported_count=newly_embedded,
            duplicate_count=semantic_candidates,
        )
    except Exception as exc:
        store.finish_job(
            tenant_id=tenant_id,
            job_id=job["id"],
            status="failed",
            error_message=str(exc),
        )
        raise

    return {
        "job_id": job["id"],
        "provider": embedder.provider_name,
        "model_name": embedder.model_name,
        "model_version": embedder.model_version,
        "dimensions": embedder.dimensions,
        "total_observations": len(observations),
        "newly_embedded": newly_embedded,
        "already_embedded": len(observations) - len(pending),
        "semantic_duplicate_candidates": semantic_candidates,
    }
