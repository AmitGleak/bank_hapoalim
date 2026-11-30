from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Values come from environment variables first, then backend/.env."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://deposit_ops:deposit_ops@localhost:5432/deposit_ops"
    kafka_bootstrap: str = "localhost:9092"
    kafka_topic: str = "deposits.events"
    kafka_consumer_group: str = "deposit-processor"
    max_upload_bytes: int = 5 * 1024 * 1024
    # Comma-separated deposit IDs whose PROCESS attempt fails; a RETRY then succeeds (retry demo)
    simulated_failure_ids: str = ""
    # Simulated work time while a deposit is PROCESSING, so the state is observable
    processing_delay_seconds: float = 1.0

    @property
    def simulated_failures(self) -> set[str]:
        return {x.strip() for x in self.simulated_failure_ids.split(",") if x.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
