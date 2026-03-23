"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Central configuration – values come from .env or environment."""

    # ── PostgreSQL ───────────────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "analytics"
    postgres_user: str = "app_user"
    postgres_password: str = "changeme_dev_only"
    postgres_readonly_user: str = "agent_reader"
    postgres_readonly_password: str = "readonly_dev_only"

    # ── Ollama ───────────────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_sql_model: str = "qwen2.5-coder:14b"
    ollama_narrator_model: str = "llama3:8b"
    ollama_num_ctx: int = 4096
    ollama_temperature: float = 0.1

    # ── FastAPI ──────────────────────────────────────────────
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000

    # ── Streamlit / Frontend ─────────────────────────────────
    frontend_port: int = 8501
    backend_api_url: str = "http://localhost:8000"

    # ── Security / Rate Limiting ─────────────────────────────
    cors_origins: str = "*"  # comma-separated list or "*"
    rate_limit_max: int = 20  # max requests per window
    rate_limit_window: int = 60  # window in seconds

    # ── Computed properties ──────────────────────────────────
    @property
    def database_url(self) -> str:
        """Async SQLAlchemy connection string (app user – full access)."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def readonly_database_url(self) -> str:
        """Async SQLAlchemy connection string (read-only agent user)."""
        return (
            f"postgresql+asyncpg://{self.postgres_readonly_user}:{self.postgres_readonly_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Singleton settings instance."""
    return Settings()
