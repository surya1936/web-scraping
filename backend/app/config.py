from pydantic_settings import BaseSettings
from pydantic import model_validator
from functools import lru_cache
import os


class Settings(BaseSettings):
    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # Auth
    # Preferred: named, per-consumer keys as "name:key,name2:key2".
    API_CLIENTS: str = ""
    # Legacy single shared key. Still honored as a fallback so existing
    # deployments keep working; treated as one client named "default".
    API_KEY: str | None = None

    # CORS - comma-separated list of allowed origins
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    # Rate limiting
    RATE_LIMIT_CREATE_JOB: str = "10/minute"

    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/scraper_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    CELERY_TASK_TIME_LIMIT: int = 300  # 5 minutes
    CELERY_TASK_SOFT_TIME_LIMIT: int = 280  # 4m 40s

    # Scraper
    OUTPUT_DIR: str = "/outputs"
    SCRAPE_TIMEOUT: int = 30
    MAX_RETRIES: int = 3
    RETRY_BACKOFF_FACTOR: float = 2.0

    # Worker
    WORKER_CONCURRENCY: int = 5

    class Config:
        env_file = ".env"
        case_sensitive = True

    @model_validator(mode="after")
    def _require_api_key_in_prod(self) -> "Settings":
        if self.APP_ENV == "production" and not self.clients_by_key:
            raise ValueError(
                "API_CLIENTS (or legacy API_KEY) must be set when APP_ENV=production "
                "(refusing to start an unauthenticated scraper API in production)"
            )
        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def clients_by_key(self) -> dict[str, str]:
        """Map API key -> client name, parsed from API_CLIENTS ("name:key,name2:key2"),
        with the legacy single API_KEY folded in as a client named "default"."""
        clients: dict[str, str] = {}
        for pair in self.API_CLIENTS.split(","):
            pair = pair.strip()
            if not pair:
                continue
            name, sep, key = pair.partition(":")
            name, key = name.strip(), key.strip()
            if sep and name and key:
                clients[key] = name
        if self.API_KEY:
            clients.setdefault(self.API_KEY, "default")
        return clients

    @property
    def keys_by_client(self) -> dict[str, str]:
        """Reverse of clients_by_key: client name -> API key. Used to sign webhooks
        with the calling client's own key."""
        return {name: key for key, name in self.clients_by_key.items()}


@lru_cache()
def get_settings() -> Settings:
    return Settings()
