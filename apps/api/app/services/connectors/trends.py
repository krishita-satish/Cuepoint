"""Extensible Google Trends Provider Adapter (honest NOT_CONFIGURED without permitted feed)."""
from __future__ import annotations

from typing import Any

from app.schemas.signals import ConnectorTestResult
from app.services.connectors.base import BaseConnector, ConnectorFetchResult
from app.services.storage import utc_now_iso


class GoogleTrendsAdapter(BaseConnector):
    connector_type = "google_trends"
    display_name = "Google Trends (Permitted Provider Adapter)"
    access_policy = "Permitted API / Licensed Export Only"
    required_env_vars = ["GOOGLE_TRENDS_PROVIDER_API_KEY"]
    description = (
        "Extensible provider interface for longitudinal search-interest data. "
        "Unofficial scraping libraries are intentionally excluded; remains NOT CONFIGURED "
        "until a permitted API provider or CSV export is attached."
    )

    def is_configured(self) -> bool:
        return False

    def validate_credentials(self) -> tuple[bool, str]:
        return (
            False,
            "NOT CONFIGURED: No official Google Trends API provider key configured. "
            "Upload permitted Trends CSV exports via CSV Ingestion.",
        )

    def test_connection(self, **kwargs: Any) -> ConnectorTestResult:
        return ConnectorTestResult(
            connector_type="google_trends",
            status="NOT_CONFIGURED",
            ok=False,
            message="NOT CONFIGURED: Unofficial scraping is disabled by policy. Attach a permitted Trends provider or import CSV.",
            checked_at=utc_now_iso(),
        )

    def fetch(self, **kwargs: Any) -> ConnectorFetchResult:
        raise RuntimeError(
            "NOT CONFIGURED: Google Trends connector requires a permitted provider adapter."
        )
