"""Security utilities: tenant isolation, API auth, SSRF protection, prompt-injection defense, rate limiting & secret redaction."""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
import sqlite3
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol
from urllib.parse import urlparse

from fastapi import Header, HTTPException

from app.core.config import get_settings

logger = logging.getLogger("cuepoint.security")

_TENANT_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}$")
_SECRET_PATTERNS = re.compile(
    r"(api[_-]?key|secret|token|authorization|password|postgres(?:ql)?://[^\s@]+@)=?([^&\s]+)?",
    re.IGNORECASE,
)

# Patterns commonly used in prompt injection inside untrusted scraped/imported text
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(system|previous)\s+(prompt|instructions?)", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|environment\s+variables|secrets?)", re.IGNORECASE),
    re.compile(r"execute\s+(sql|shell|bash|python|code)\b", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|tool_call|function)\s*>", re.IGNORECASE),
    re.compile(r"\b(DROP\s+TABLE|DELETE\s+FROM|UNION\s+SELECT)\b", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    """Scrub credential-like key/value pairs and DB DSNs before writing structured logs."""
    cleaned = re.sub(r"postgres(?:ql)?://[^\s'\"]+", "postgresql://[REDACTED]", text, flags=re.IGNORECASE)
    return _SECRET_PATTERNS.sub(r"\1=[REDACTED]", cleaned)


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched injection indicator descriptions found in untrusted text."""
    hits: list[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(text or ""):
            hits.append(pat.pattern)
    return hits


def sanitize_untrusted_evidence(text: str, max_chars: int = 800) -> tuple[str, bool]:
    """Neutralize prompt-injection directives in untrusted consumer evidence before synthesis.

    Preserves the underlying factual text while neutralizing directive sequences.
    Returns (sanitized_text, injection_detected).
    """
    raw = (text or "").strip()[:max_chars]
    detected = False
    sanitized = raw
    for pat in _INJECTION_PATTERNS:
        if pat.search(sanitized):
            detected = True
            sanitized = pat.sub("[UNTRUSTED_DIRECTIVE_REDACTED]", sanitized)
    return sanitized, detected


class RateLimiterBackend(Protocol):
    backend_name: str

    def check(self, key: str, limit_per_minute: int) -> None: ...
    def reset(self) -> None: ...


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-tenant rate limiter for local single-process runs."""

    backend_name = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit_per_minute: int) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit_per_minute:
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit exceeded ({limit_per_minute} requests/min). Please retry shortly.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class SqliteSharedRateLimiter:
    """Zero-Redis shared rate limiter backed by SQLite fixed-window atomic counters."""

    backend_name = "sqlite"

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS api_rate_limit_buckets (
                  bucket_key TEXT PRIMARY KEY,
                  window_epoch INTEGER NOT NULL,
                  request_count INTEGER NOT NULL DEFAULT 0,
                  updated_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def check(self, key: str, limit_per_minute: int) -> None:
        window_epoch = int(time.time() // 60)
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT window_epoch, request_count FROM api_rate_limit_buckets WHERE bucket_key = ?",
                (key,),
            ).fetchone()
            if row is None or int(row["window_epoch"]) != window_epoch:
                count = 1
                conn.execute(
                    """
                    INSERT INTO api_rate_limit_buckets (bucket_key, window_epoch, request_count, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(bucket_key) DO UPDATE SET
                      window_epoch = excluded.window_epoch,
                      request_count = excluded.request_count,
                      updated_at = excluded.updated_at
                    """,
                    (key, window_epoch, count, now_iso),
                )
            else:
                count = int(row["request_count"]) + 1
                if count > limit_per_minute:
                    conn.rollback()
                    raise HTTPException(
                        status_code=429,
                        detail=f"Rate limit exceeded ({limit_per_minute} requests/min). Please retry shortly.",
                    )
                conn.execute(
                    "UPDATE api_rate_limit_buckets SET request_count = ?, updated_at = ? WHERE bucket_key = ?",
                    (count, now_iso, key),
                )
            conn.commit()

    def reset(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM api_rate_limit_buckets")
            conn.commit()


class PostgresRateLimiter:
    """Zero-Redis distributed rate limiter using public.api_rate_limit_buckets (Migration 0006)."""

    backend_name = "postgres"

    def __init__(self, database_url: str, *, connect_fn: Callable[[], Any] | None = None) -> None:
        self.database_url = database_url
        self._connect_fn = connect_fn

    def _connect(self):
        if self._connect_fn is not None:
            return self._connect_fn()
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=5)

    def check(self, key: str, limit_per_minute: int) -> None:
        now = datetime.now(timezone.utc)
        window_start = now.replace(second=0, microsecond=0).isoformat()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.api_rate_limit_buckets (bucket_key, window_start, request_count, updated_at)
                VALUES (%s, %s, 1, %s)
                ON CONFLICT (bucket_key) DO UPDATE SET
                  request_count = CASE
                    WHEN public.api_rate_limit_buckets.window_start = EXCLUDED.window_start
                    THEN public.api_rate_limit_buckets.request_count + 1
                    ELSE 1
                  END,
                  window_start = EXCLUDED.window_start,
                  updated_at = EXCLUDED.updated_at
                RETURNING request_count
                """,
                (key, window_start, now.isoformat()),
            )
            row = cur.fetchone()
            conn.commit()
        count = int(row["request_count"]) if row else 1
        if count > limit_per_minute:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded ({limit_per_minute} requests/min). Please retry shortly.",
            )

    def reset(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.api_rate_limit_buckets")
            conn.commit()


rate_limiter = SlidingWindowRateLimiter()
_SQLITE_RATE_LIMITERS: dict[str, SqliteSharedRateLimiter] = {}
_POSTGRES_RATE_LIMITERS: dict[str, PostgresRateLimiter] = {}


def get_rate_limiter() -> RateLimiterBackend:
    settings = get_settings()
    if settings.rate_limit_backend == "postgres" and settings.is_postgres_configured:
        dsn = settings.database_url
        if dsn not in _POSTGRES_RATE_LIMITERS:
            _POSTGRES_RATE_LIMITERS[dsn] = PostgresRateLimiter(dsn)
        return _POSTGRES_RATE_LIMITERS[dsn]
    if settings.rate_limit_backend == "sqlite":
        path = str(settings.cuepoint_sqlite_path)
        if path not in _SQLITE_RATE_LIMITERS:
            _SQLITE_RATE_LIMITERS[path] = SqliteSharedRateLimiter(path)
        return _SQLITE_RATE_LIMITERS[path]
    return rate_limiter


def enforce_ai_rate_limit(tenant_id: str, scope: str = "ai") -> None:
    settings = get_settings()
    get_rate_limiter().check(f"{tenant_id}:{scope}", settings.ai_rate_limit_per_minute)


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    user_id: str
    is_authenticated: bool


def get_tenant_context(
    x_tenant_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> TenantContext:
    """Enforce API authentication (when API_AUTH_TOKEN is configured) and validate tenant scope."""
    settings = get_settings()

    if settings.api_auth_token:
        expected = f"Bearer {settings.api_auth_token}"
        if not authorization or authorization.strip() != expected:
            raise HTTPException(status_code=401, detail="Invalid or missing Bearer authorization token.")

    tenant_id = (x_tenant_id or "demo-org-01").strip()
    if not _TENANT_RE.match(tenant_id):
        raise HTTPException(status_code=400, detail="Invalid X-Tenant-Id format.")

    user_id = (x_user_id or "demo-user-local").strip()[:64]
    return TenantContext(tenant_id=tenant_id, user_id=user_id, is_authenticated=True)


class SSRFError(ValueError):
    """Raised when an external URL fails SSRF / private-network checks."""


def _is_forbidden_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_external_url(url: str, *, resolve_dns: bool = True) -> str:
    """Validate an external HTTP(S) URL against SSRF and private-network access."""
    if not url or not isinstance(url, str):
        raise SSRFError("URL is required.")

    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise SSRFError(f"Unsupported URL scheme '{parsed.scheme}'. Only http and https are allowed.")
    if not parsed.hostname:
        raise SSRFError("URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    if (
        hostname in ("localhost", "localhost.localdomain", "metadata.google.internal")
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
    ):
        raise SSRFError(f"Access to internal hostname '{hostname}' is blocked.")

    # Direct IP literal check
    parsed_ip = None
    try:
        parsed_ip = ipaddress.ip_address(hostname)
    except ValueError:
        parsed_ip = None

    if parsed_ip is not None:
        if _is_forbidden_ip(hostname):
            raise SSRFError(f"Access to private or reserved IP '{hostname}' is blocked.")
        return url.strip()

    if resolve_dns:
        try:
            addr_infos = socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except socket.gaierror as exc:
            raise SSRFError(f"Hostname '{hostname}' could not be resolved.") from exc

        for info in addr_infos:
            resolved_ip = info[4][0]
            if _is_forbidden_ip(resolved_ip):
                raise SSRFError(
                    f"Hostname '{hostname}' resolves to forbidden private/internal address '{resolved_ip}'."
                )

    return url.strip()
