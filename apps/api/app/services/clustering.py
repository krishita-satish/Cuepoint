"""Traceable Semantic Observation Clustering Engine (density/cosine graph clustering)."""
from __future__ import annotations

import math
import re
import uuid
from collections import Counter
from typing import Any

from app.core.config import get_settings
from app.services.embeddings import cosine_similarity, get_embedding_adapter, run_embedding_pipeline
from app.services.normalization import canonicalize_for_hash
from app.services.storage import SignalStore, utc_now_iso

_TITLE_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "have", "after", "very",
    "just", "into", "when", "they", "them", "been", "were", "also", "about", "your",
    "more", "than", "then", "will", "would", "could", "should", "really", "makes",
    "skin", "product", "feel", "feels", "using", "used", "every", "never", "still",
    "even", "much", "some", "over", "only", "most", "like",
}


def _compute_centroid(vectors: list[list[float]]) -> list[float]:
    if not vectors:
        return []
    dims = len(vectors[0])
    acc = [0.0] * dims
    for v in vectors:
        for i in range(dims):
            acc[i] += v[i]
    norm = math.sqrt(sum(x * x for x in acc))
    if norm == 0.0:
        return [0.0] * dims
    return [round(x / norm, 5) for x in acc]


def _extract_cluster_keywords(texts: list[str], top_k: int = 4) -> list[str]:
    counts: Counter[str] = Counter()
    for text in texts:
        tokens = set(re.findall(r"[a-z]{3,}", canonicalize_for_hash(text)))
        for tok in tokens:
            if tok not in _TITLE_STOPWORDS:
                counts[tok] += 1
    return [word for word, _ in counts.most_common(top_k)]


def cluster_tenant_observations(
    *,
    store: SignalStore,
    tenant_id: str,
    similarity_threshold: float | None = None,
    min_cluster_size: int = 2,
    processing_version: str = "cuepoint-cluster-v2.0",
) -> dict[str, Any]:
    """Ensure observations are embedded, then group related signals into traceable clusters."""
    settings = get_settings()
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.cluster_similarity_threshold
    )

    # Ensure incremental embeddings exist first
    adapter = get_embedding_adapter()
    run_embedding_pipeline(store=store, tenant_id=tenant_id, adapter=adapter)

    job = store.create_job(
        tenant_id=tenant_id,
        job_type="clustering_run",
        source_type="clustering_engine",
        status="running",
        metadata={
            "similarity_threshold": threshold,
            "min_cluster_size": min_cluster_size,
            "processing_version": processing_version,
        },
    )

    observations = store.list_observations(tenant_id, limit=500)
    obs_by_id = {o["id"]: o for o in observations}
    embeddings = [
        e
        for e in store.list_embeddings(tenant_id, model_name=adapter.model_name)
        if e["observation_id"] in obs_by_id
    ]

    # Build cosine similarity adjacency graph and extract connected components
    n = len(embeddings)
    adj: list[list[int]] = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            sim = cosine_similarity(embeddings[i]["vector"], embeddings[j]["vector"])
            if sim >= threshold:
                adj[i].append(j)
                adj[j].append(i)

    visited = [False] * n
    components: list[list[int]] = []
    for i in range(n):
        if visited[i]:
            continue
        stack = [i]
        visited[i] = True
        comp: list[int] = []
        while stack:
            curr = stack.pop()
            comp.append(curr)
            for nxt in adj[curr]:
                if not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
        if len(comp) >= min_cluster_size:
            components.append(comp)

    now = utc_now_iso()
    clusters_to_save: list[dict[str, Any]] = []
    memberships_to_save: list[dict[str, Any]] = []

    for comp in sorted(components, key=len, reverse=True):
        cluster_id = f"clu-{uuid.uuid4().hex[:10]}"
        member_embeds = [embeddings[idx] for idx in comp]
        member_obs = [obs_by_id[e["observation_id"]] for e in member_embeds]
        centroid = _compute_centroid([e["vector"] for e in member_embeds])

        scored_members = sorted(
            [
                (obs, cosine_similarity(emb["vector"], centroid))
                for obs, emb in zip(member_obs, member_embeds)
            ],
            key=lambda pair: pair[1],
            reverse=True,
        )

        # Derive transparent cluster metadata strictly from actual member observations
        keywords = _extract_cluster_keywords([o["normalized_content"] for o in member_obs])
        categories = [o["product_category"] for o in member_obs if o.get("product_category")]
        dominant_category = Counter(categories).most_common(1)[0][0] if categories else None
        distinct_sources = len({o["source_name"] for o in member_obs})

        timestamps = sorted(
            [
                ts
                for ts in (o.get("published_at") or o.get("collected_at") for o in member_obs)
                if ts
            ]
        )
        first_obs = timestamps[0] if timestamps else None
        last_obs = timestamps[-1] if timestamps else None

        keyword_label = " / ".join(w.capitalize() for w in keywords[:3]) if keywords else "Grouped Consumer Signal"
        title = f"{dominant_category}: {keyword_label}" if dominant_category else keyword_label
        description = (
            f"Generated thematic cluster grouping {len(member_obs)} observations across "
            f"{distinct_sources} distinct source(s) sharing recurring terms ({', '.join(keywords) or 'semantic similarity'}). "
            f"Inspect original observations before treating this theme as verified demand."
        )

        if len(member_obs) >= 5 and distinct_sources >= 2:
            confidence = "high"
        elif len(member_obs) >= 3:
            confidence = "medium"
        else:
            confidence = "low"

        clusters_to_save.append(
            {
                "id": cluster_id,
                "title": title,
                "description": description,
                "product_category": dominant_category,
                "observation_count": len(member_obs),
                "distinct_source_count": distinct_sources,
                "first_observed_at": first_obs,
                "last_observed_at": last_obs,
                "confidence": confidence,
                "processing_version": processing_version,
                "created_at": now,
            }
        )

        for rank, (obs, sim_score) in enumerate(scored_members):
            memberships_to_save.append(
                {
                    "cluster_id": cluster_id,
                    "observation_id": obs["id"],
                    "similarity_to_centroid": max(0.0, sim_score),
                    "is_representative": rank < 3,
                    "processing_version": processing_version,
                    "created_at": now,
                }
            )

    store.replace_clusters(tenant_id, clusters_to_save, memberships_to_save)
    store.finish_job(
        tenant_id=tenant_id,
        job_id=job["id"],
        status="completed",
        retrieved_count=len(embeddings),
        imported_count=len(memberships_to_save),
    )

    return {
        "job_id": job["id"],
        "clusters_created": len(clusters_to_save),
        "clustered_observations": len(memberships_to_save),
        "unclustered_observations": max(0, len(embeddings) - len(memberships_to_save)),
        "processing_version": processing_version,
        "similarity_threshold": threshold,
    }
