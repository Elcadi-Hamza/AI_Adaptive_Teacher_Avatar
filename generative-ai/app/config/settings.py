from typing import Literal
from pathlib import Path

from pydantic import field_validator, SecretStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    llm_provider: Literal["groq", "ollama"] = "groq"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-20b"
    groq_timeout: float = Field(default=45, gt=0)

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"

    embedding_model: str = "intfloat/multilingual-e5-small"

    qdrant_path: str = str(PROJECT_ROOT / "data" / "processed" / "qdrant")
    qdrant_collection: str = "teacher_knowledge"

    courses_path: str = str(PROJECT_ROOT / "data" / "courses")
    metadata_path: str = str(
        PROJECT_ROOT / "data" / "courses" / "metadata" / "sources.json"
    )

    top_k: int = 5

    # Calibrated for intfloat/multilingual-e5-small on the course corpus:
    # relevant French questions score >= 0.81, out-of-domain queries stay below.
    retrieval_score_threshold: float = 0.81

    chunk_size: int = 500
    chunk_overlap: int = 80

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @field_validator(
        "qdrant_path",
        "courses_path",
        "metadata_path",
        mode="after"
    )
    @classmethod
    def resolve_path(cls, value: str) -> str:
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return str(path)


settings = Settings()
