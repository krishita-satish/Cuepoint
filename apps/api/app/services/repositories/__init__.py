"""Consistent Repository Provider Factory (PostgreSQL/pgvector vs SQLite Local Fallback).

CRITICAL CONSISTENCY INVARIANT:
When DB_PROVIDER=postgres (or auto with DATABASE_URL configured), ALL Phase 3
operations resolve to PostgresSignalRepository. No endpoint ever silently mixes
reads from SQLite with writes to PostgreSQL.
"""
from __future__ import annotations

from app.core.config import get_settings
from app.services.repositories.base import DatabaseHealth, Phase3Repository
from app.services.repositories.postgres_repo import PostgresSignalRepository
from app.services.repositories.postgres_validation import PostgresValidationRepository
from app.services.repositories.sqlite_phase3 import SqlitePhase3Repository
from app.services.repositories.sqlite_validation import SqliteValidationRepository
from app.services.repositories.validation_base import ValidationRepository
from app.services.storage import SignalStore, get_signal_store

_SQLITE_REPO_CACHE: dict[int, SqlitePhase3Repository] = {}
_POSTGRES_REPO_CACHE: dict[str, PostgresSignalRepository] = {}
_SQLITE_VAL_CACHE: dict[int, SqliteValidationRepository] = {}
_POSTGRES_VAL_CACHE: dict[str, PostgresValidationRepository] = {}


def clear_repository_caches() -> None:
    _SQLITE_REPO_CACHE.clear()
    _POSTGRES_REPO_CACHE.clear()
    _SQLITE_VAL_CACHE.clear()
    _POSTGRES_VAL_CACHE.clear()


def get_validation_repository(store: SignalStore | None = None) -> ValidationRepository:
    """Return the consistently configured Phase 4 Validation Repository."""
    settings = get_settings()
    if settings.active_db_backend == "postgres":
        if not settings.is_postgres_configured:
            raise RuntimeError(
                "DB_PROVIDER=postgres is explicitly configured, but DATABASE_URL is missing or invalid. "
                "Refusing silent fallback to SQLite for Validation Lab."
            )
        dsn = settings.database_url
        if dsn not in _POSTGRES_VAL_CACHE:
            _POSTGRES_VAL_CACHE[dsn] = PostgresValidationRepository(dsn)
        return _POSTGRES_VAL_CACHE[dsn]

    active_store = store or get_signal_store()
    key = id(active_store)
    if key not in _SQLITE_VAL_CACHE:
        _SQLITE_VAL_CACHE[key] = SqliteValidationRepository(active_store)
    return _SQLITE_VAL_CACHE[key]


def get_phase3_repository(store: SignalStore | None = None) -> Phase3Repository:
    """Return the consistently configured persistence repository for the active provider."""
    settings = get_settings()

    if settings.active_db_backend == "postgres":
        if not settings.is_postgres_configured:
            raise RuntimeError(
                "DB_PROVIDER=postgres is explicitly configured, but DATABASE_URL is missing or invalid. "
                "Refusing silent fallback to SQLite."
            )
        dsn = settings.database_url
        if dsn not in _POSTGRES_REPO_CACHE:
            _POSTGRES_REPO_CACHE[dsn] = PostgresSignalRepository(dsn)
        return _POSTGRES_REPO_CACHE[dsn]

    active_store = store or get_signal_store()
    key = id(active_store)
    if key not in _SQLITE_REPO_CACHE:
        _SQLITE_REPO_CACHE[key] = SqlitePhase3Repository(active_store)
    return _SQLITE_REPO_CACHE[key]


def get_database_health(store: SignalStore | None = None) -> DatabaseHealth:
    """Report truthful database backend health — NEVER claims SQLite is PostgreSQL."""
    settings = get_settings()
    if settings.active_db_backend == "postgres":
        if not settings.is_postgres_configured:
            return DatabaseHealth(
                provider="postgres",
                status="UNAVAILABLE",
                pgvector_available=False,
                is_production_postgres=True,
                details="DB_PROVIDER=postgres configured without valid DATABASE_URL.",
            )
        return get_phase3_repository(store).health()
    return get_phase3_repository(store).health()
