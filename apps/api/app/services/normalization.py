"""Normalization, URL canonicalization, timestamp parsing, language detection & duplicate analysis."""
from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)

_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
}

_STOPWORDS: dict[str, set[str]] = {
    "en": {"the", "and", "is", "for", "with", "this", "that", "after", "my", "too", "not", "was"},
    "es": {"el", "la", "los", "las", "para", "con", "una", "pero", "muy", "que", "este"},
    "fr": {"le", "la", "les", "pour", "avec", "une", "mais", "très", "dans", "pas"},
    "de": {"der", "die", "das", "und", "mit", "für", "nicht", "aber", "sehr", "nach"},
}


def normalize_content(raw: str) -> str:
    """Apply Unicode NFKC normalization, HTML entity decoding, tag removal, and whitespace cleanup."""
    unescaped = html.unescape(raw or "")
    no_tags = _HTML_TAG_RE.sub(" ", unescaped)
    normalized = unicodedata.normalize("NFKC", no_tags)
    return _WHITESPACE_RE.sub(" ", normalized).strip()


def canonicalize_for_hash(text: str) -> str:
    cleaned = normalize_content(text).lower()
    no_punct = _PUNCT_RE.sub(" ", cleaned)
    return _WHITESPACE_RE.sub(" ", no_punct).strip()


def compute_content_hash(text: str) -> str:
    return hashlib.sha256(canonicalize_for_hash(text).encode("utf-8")).hexdigest()


def canonicalize_url(raw_url: str | None) -> str | None:
    """Normalize scheme/host, drop tracking query params and fragments, sort remaining query keys."""
    if not raw_url or not raw_url.strip():
        return None
    parsed = urlparse(raw_url.strip())
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return None

    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443) or port is None:
        netloc = host
    else:
        netloc = f"{host}:{port}"

    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]

    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    filtered_query.sort(key=lambda pair: (pair[0], pair[1]))
    query = urlencode(filtered_query)

    return urlunparse((scheme, netloc, path, "", query, ""))


def standardize_timestamp(raw: str | None) -> tuple[str | None, str | None]:
    """Parse common ISO-8601, RSS RFC-2822, and date formats to UTC ISO-8601.

    Returns (iso_utc_string, error_message).
    """
    if raw is None or not str(raw).strip():
        return None, None

    value = str(raw).strip()

    # 1. ISO-8601 (including trailing Z)
    iso_candidate = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(), None
    except ValueError:
        pass

    # 2. Common tabular date formats
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d",
        "%m/%d/%Y",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%b %d, %Y",
    ):
        try:
            dt = datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
            return dt.isoformat(), None
        except ValueError:
            continue

    # 3. RFC-2822 (RSS pubDate)
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(), None
    except (TypeError, ValueError):
        pass

    return None, f"Unrecognized timestamp format: '{value}'"


def detect_language(text: str, hint: str | None = None) -> str:
    """Lightweight deterministic language detection with script + stopword scoring."""
    if hint and re.match(r"^[a-zA-Z]{2,3}(-[a-zA-Z]{2})?$", hint.strip()):
        return hint.strip().lower()[:2]

    sample = normalize_content(text)
    if not sample:
        return "und"

    # Script checks
    if any("\u0900" <= ch <= "\u097F" for ch in sample):
        return "hi"
    if any("\u4E00" <= ch <= "\u9FFF" for ch in sample):
        return "zh"
    if any("\u0600" <= ch <= "\u06FF" for ch in sample):
        return "ar"

    tokens = set(re.findall(r"[a-zA-ZÀ-ÿ]+", sample.lower()))
    if not tokens:
        return "und"

    best_lang = "en"
    best_hits = 0
    for lang, words in _STOPWORDS.items():
        hits = len(tokens & words)
        if hits > best_hits:
            best_hits = hits
            best_lang = lang
    return best_lang


def lexical_similarity(text_a: str, text_b: str) -> float:
    """Combined token Jaccard + character 3-gram Dice score for near-duplicate detection."""
    a = canonicalize_for_hash(text_a)
    b = canonicalize_for_hash(text_b)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    tok_a = set(a.split())
    tok_b = set(b.split())
    jaccard = len(tok_a & tok_b) / len(tok_a | tok_b) if (tok_a | tok_b) else 0.0

    grams_a = {a[i : i + 3] for i in range(max(0, len(a) - 2))}
    grams_b = {b[i : i + 3] for i in range(max(0, len(b) - 2))}
    dice = (
        (2 * len(grams_a & grams_b)) / (len(grams_a) + len(grams_b))
        if (grams_a and grams_b)
        else jaccard
    )
    return round(0.6 * jaccard + 0.4 * dice, 4)
