"""Repository contracts & embedding-space dimension safety helpers (Phase 3.1 Parity)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class EmbeddingSpaceError(ValueError):
    """Raised when vectors from incompatible dimensions/models are compared or inserted."""


def validate_vector_dimensions(vector: list[float], expected_dimensions: int, model_name: str) -> None:
    if not vector:
        raise EmbeddingSpaceError(f"Empty embedding vector for model '{model_name}'.")
    if len(vector) != expected_dimensions:
        raise EmbeddingSpaceError(
            f"Vector dimension mismatch for model '{model_name}': "
            f"got {len(vector)}, expected {expected_dimensions}. Cannot mix incompatible embedding spaces."
        )


@dataclass(frozen=True)
class DatabaseHealth:
    provider: str  # "postgres" | "sqlite"
    status: str  # "CONNECTED" | "LOCAL_FALLBACK" | "UNAVAILABLE"
    pgvector_available: bool
    is_production_postgres: bool
    details: str


class Phase3Repository(Protocol):
    def health(self) -> DatabaseHealth: ...

    def semantic_search_observations(
        self,
        tenant_id: str,
        query_vector: list[float],
        *,
        model_name: str,
        model_version: str,
        expected_dimensions: int,
        limit: int = 10,
    ) -> list[dict[str, Any]]: ...

    def save_classification(self, record: dict[str, Any]) -> dict[str, Any]: ...
    def list_classifications(
        self,
        tenant_id: str,
        review_status: str | None = None,
        *,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[dict[str, Any]]: ...
    def get_classification(self, tenant_id: str, classification_id: str) -> dict[str, Any] | None: ...
    def review_classification(
        self,
        tenant_id: str,
        classification_id: str,
        *,
        reviewer_id: str,
        action: str,
        updates: dict[str, Any] | None = None,
        notes: str | None = None,
    ) -> dict[str, Any] | None: ...
    def archive_classification(self, tenant_id: str, classification_id: str) -> bool: ...

    def record_demand_stage(self, record: dict[str, Any]) -> dict[str, Any]: ...
    def list_demand_history(
        self,
        tenant_id: str,
        subject_id: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]: ...

    def create_competitor_offering(self, record: dict[str, Any]) -> dict[str, Any]: ...
    def list_competitor_offerings(
        self,
        tenant_id: str,
        category: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[dict[str, Any]]: ...
    def archive_competitor_offering(self, tenant_id: str, offering_id: str) -> bool: ...

    def save_market_gap(self, record: dict[str, Any]) -> dict[str, Any]: ...
    def list_market_gaps(self, tenant_id: str, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]: ...

    def create_conversation(self, tenant_id: str, user_id: str, title: str) -> dict[str, Any]: ...
    def list_conversations(self, tenant_id: str, user_id: str | None = None) -> list[dict[str, Any]]: ...
    def rename_conversation(self, tenant_id: str, conversation_id: str, title: str) -> dict[str, Any] | None: ...
    def delete_conversation(self, tenant_id: str, conversation_id: str) -> bool: ...
    def add_research_message(self, record: dict[str, Any], citations: list[dict[str, Any]] | None = None) -> dict[str, Any]: ...
    def get_conversation_messages(self, tenant_id: str, conversation_id: str) -> list[dict[str, Any]]: ...

    def create_forecast(self, forecast: dict[str, Any], snapshot_hash: str) -> dict[str, Any]: ...
    def list_forecasts(
        self,
        tenant_id: str,
        status: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]: ...
    def get_forecast(self, tenant_id: str, forecast_id: str) -> dict[str, Any] | None: ...
    def record_forecast_evaluation(self, evaluation: dict[str, Any]) -> dict[str, Any]: ...

    def save_report(
        self,
        report: dict[str, Any],
        snapshot_payload: dict[str, Any],
        observation_ids: list[str],
        snapshot_hash: str,
    ) -> dict[str, Any]: ...
    def list_reports(self, tenant_id: str, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]: ...
    def get_report(self, tenant_id: str, report_id: str) -> dict[str, Any] | None: ...

    def write_audit_log(
        self,
        tenant_id: str,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        details: dict[str, Any] | None = None,
    ) -> None: ...
    def list_audit_logs(self, tenant_id: str, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]: ...
