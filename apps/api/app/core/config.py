"""Runtime configuration for Cuepoint Intelligence Platform (Phase 3)."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Cuepoint Signal & Intelligence API"
    app_version: str = "0.3.1-hardened"
    environment: str = "development"

    # Persistence configuration
    # Supported: auto | postgres | sqlite
    db_provider: str = "auto"
    database_url: str = ""
    cuepoint_sqlite_path: str = "./data/cuepoint.db"

    # Optional Supabase production credentials
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # AI / LLM & Embedding configuration (provider-independent)
    # Supported LLM providers: deterministic | openai | anthropic | ollama
    ai_provider: str = "deterministic"
    ai_embedding_provider: str = "local_tfidf"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ai_chat_model: str = "gpt-4o-mini"
    ai_embedding_model: str = "cuepoint-local-ngram-v1"
    ai_request_timeout_seconds: int = 25
    ai_max_retries: int = 2
    ai_rate_limit_per_minute: int = 30

    # Rate-limiting & Background Job Controls
    # Supported rate_limit_backend: memory | sqlite | postgres
    rate_limit_backend: str = "memory"
    job_stale_timeout_seconds: int = 900

    # Signal & Forecasting thresholds
    embedding_similarity_threshold: float = 0.72
    near_duplicate_threshold: float = 0.80
    cluster_similarity_threshold: float = 0.38
    forecast_min_history_points: int = 3
    forecast_calibration_min_evals: int = 5

    # Permitted Source Connector Credentials (never hardcoded)
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "cuepoint-intel/0.3.0"

    youtube_api_key: str = ""
    youtube_daily_quota_limit: int = 10000

    # RSS Security Controls
    rss_max_response_bytes: int = 2_097_152  # 2 MiB
    rss_timeout_seconds: int = 10
    rss_max_redirects: int = 3

    # CSV Ingestion Controls
    csv_max_file_bytes: int = 5_242_880  # 5 MiB
    csv_max_rows: int = 10_000

    # Security & Auth
    api_cors_origins: str = "http://localhost:3000"
    api_auth_token: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]

    @property
    def is_supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)

    @property
    def is_postgres_configured(self) -> bool:
        return bool(self.database_url and self.database_url.startswith(("postgres://", "postgresql://")))

    @property
    def active_db_backend(self) -> str:
        if self.db_provider == "postgres":
            return "postgres"
        if self.db_provider == "sqlite":
            return "sqlite"
        return "postgres" if self.is_postgres_configured else "sqlite"

    @property
    def is_external_llm_configured(self) -> bool:
        if self.ai_provider == "openai":
            return bool(self.openai_api_key)
        if self.ai_provider == "anthropic":
            return bool(self.anthropic_api_key)
        if self.ai_provider == "ollama":
            return bool(self.ollama_base_url)
        return False

    @property
    def data_mode(self) -> str:
        return "live" if (self.is_supabase_configured or self.is_postgres_configured) else "demo"


@lru_cache
def get_settings() -> Settings:
    return Settings()
