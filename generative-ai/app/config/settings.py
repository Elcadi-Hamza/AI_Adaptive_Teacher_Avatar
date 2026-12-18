from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"

    embedding_model: str = "intfloat/multilingual-e5-small"

    qdrant_path: str = "./data/processed/qdrant"
    qdrant_collection: str = "teacher_knowledge"

    top_k: int = 5

    chunk_size: int = 500
    chunk_overlap: int = 80

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()