"""Static verification tests for Supabase SQL migrations & RLS coverage."""
from __future__ import annotations

from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "supabase" / "migrations"

REQUIRED_TABLES = [
    "users",
    "organizations",
    "organization_memberships",
    "user_preferences",
    "industries",
    "product_categories",
    "data_sources",
    "imported_datasets",
    "raw_observations",
    "normalized_observations",
    "consumer_problems",
    "problem_clusters",
    "trend_signals",
    "competitor_profiles",
    "competitor_products",
    "product_opportunities",
    "opportunity_scores",
    "evidence_references",
    "research_reports",
    "saved_opportunities",
    "validation_experiments",
    "validation_results",
    "ai_research_conversations",
    "subscription_plans",
]


def test_all_24_required_tables_exist_in_initial_migration() -> None:
    schema_sql = (MIGRATIONS_DIR / "0001_initial_schema.sql").read_text(encoding="utf-8")
    for table in REQUIRED_TABLES:
        assert f"CREATE TABLE IF NOT EXISTS public.{table}" in schema_sql, (
            f"Missing table definition: public.{table}"
        )


def test_all_24_tables_have_rls_enabled() -> None:
    rls_sql = (MIGRATIONS_DIR / "0002_rls_policies.sql").read_text(encoding="utf-8")
    for table in REQUIRED_TABLES:
        assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;" in rls_sql, (
            f"Missing RLS enablement for table: public.{table}"
        )


def test_database_constraints_prevent_demo_masquerading_as_verified() -> None:
    schema_sql = (MIGRATIONS_DIR / "0001_initial_schema.sql").read_text(encoding="utf-8")
    assert "chk_problem_demo_integrity" in schema_sql
    assert "chk_trend_demo_integrity" in schema_sql
    assert "chk_opportunity_demo_integrity" in schema_sql


def test_env_example_contains_no_hardcoded_secrets() -> None:
    env_example = (MIGRATIONS_DIR.parent.parent / ".env.example").read_text(encoding="utf-8")
    for key in ["SUPABASE_SERVICE_ROLE_KEY=", "OPENAI_API_KEY=", "REDDIT_CLIENT_SECRET=", "YOUTUBE_API_KEY="]:
        assert f"{key}\n" in env_example or env_example.endswith(key), (
            f"Expected blank template value for {key} in .env.example"
        )
