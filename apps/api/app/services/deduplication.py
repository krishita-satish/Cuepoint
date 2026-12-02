"""Observation normalization and deduplication utilities.

Prevents duplicate comments or reposts from inflating consumer problem counts.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]")


def normalize_text(text: str) -> str:
    lowered = text.strip().lower()
    no_punct = _PUNCT_RE.sub(" ", lowered)
    return _WHITESPACE_RE.sub(" ", no_punct).strip()


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def token_jaccard_similarity(a: str, b: str) -> float:
    tokens_a = set(normalize_text(a).split())
    tokens_b = set(normalize_text(b).split())
    if not tokens_a and not tokens_b:
        return 1.0
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


@dataclass(frozen=True)
class DeduplicationResult:
    canonical_texts: list[str]
    raw_count: int
    independent_count: int
    duplicates_removed: int


def deduplicate_observations(texts: list[str], similarity_threshold: float = 0.85) -> DeduplicationResult:
    """Remove exact and near-duplicate observations using hash + Jaccard token similarity."""
    seen_hashes: set[str] = set()
    canonical: list[str] = []

    for raw in texts:
        cleaned = raw.strip()
        if not cleaned:
            continue
        h = content_hash(cleaned)
        if h in seen_hashes:
            continue
        if any(token_jaccard_similarity(cleaned, existing) >= similarity_threshold for existing in canonical):
            continue
        seen_hashes.add(h)
        canonical.append(cleaned)

    raw_non_empty = sum(1 for t in texts if t.strip())
    return DeduplicationResult(
        canonical_texts=canonical,
        raw_count=raw_non_empty,
        independent_count=len(canonical),
        duplicates_removed=raw_non_empty - len(canonical),
    )
