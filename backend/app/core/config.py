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

    # --- Policies / RAG ---
    elasticsearch_url: str = "http://localhost:9200"
    policy_index: str = "policies"
    policies_dir: Path = BACKEND_DIR.parent / "policies"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    policy_chunk_size: int = 400  # characters per chunk (chunk_by_char)
    policy_chunk_overlap: int = 60  # characters shared by consecutive chunks
    policy_search_k: int = 4
    policy_min_similarity: float = 0.35  # kNN cosine cut-off; below it a chunk is "not relevant"

    # --- Assistant (agent) ---
    # ANTHROPIC_API_KEY is deliberately NOT a field here and must never be put in .env:
    # it is read from the process environment by the Anthropic SDK.
    anthropic_model: str = "claude-haiku-5-5"
    assistant_max_iterations: int = 6
    assistant_max_tokens: int = 4000

    @property
    def simulated_failures(self) -> set[str]:
        return {x.strip() for x in self.simulated_failure_ids.split(",") if x.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
