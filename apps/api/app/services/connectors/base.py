"""Modular Source Connector base protocol & normalized item contract."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.schemas.signals import ConnectorDescriptor, ConnectorTestResult, SourceType


@dataclass
class RetrievedSignal:
    source_type: SourceType
    source_name: str
    source_record_id: str | None
    original_url: str | None
    content: str
    author_reference: str | None = None
    published_at: str | None = None
    product_category: str | None = None
    brand_reference: str | None = None
    geography: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ConnectorFetchResult:
    items: list[RetrievedSignal]
    next_cursor: str | None = None
    rate_limit_remaining: int | None = None
    quota_units_used: int = 0
    warnings: list[str] = field(default_factory=list)


class BaseConnector(ABC):
    connector_type: SourceType
    display_name: str
    access_policy: str
    required_env_vars: list[str]
    description: str

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def validate_credentials(self) -> tuple[bool, str]: ...

    @abstractmethod
    def test_connection(self, **kwargs: Any) -> ConnectorTestResult: ...

    @abstractmethod
    def fetch(self, **kwargs: Any) -> ConnectorFetchResult: ...

    def describe(self, state: dict[str, Any] | None = None) -> ConnectorDescriptor:
        configured = self.is_configured()
        state = state or {}
        if not configured:
            status = "NOT_CONFIGURED"
        else:
            status = state.get("status") or "READY"
        return ConnectorDescriptor(
            connector_type=self.connector_type,
            display_name=self.display_name,
            access_policy=self.access_policy,
            status=status,
            configured=configured,
            required_env_vars=self.required_env_vars,
            last_tested_at=state.get("last_tested_at"),
            last_synced_at=state.get("last_synced_at"),
            last_attempted_at=state.get("last_attempted_at"),
            last_error=state.get("last_error"),
            quota_info=state.get("quota_info", {}),
            description=self.description,
        )
