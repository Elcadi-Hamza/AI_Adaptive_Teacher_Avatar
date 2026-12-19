from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config.settings import settings


class EmbeddingService:

    def __init__(self):

        self.model = SentenceTransformer(
            settings.embedding_model
        )

    def embed_documents(self, texts: list[str]):

        inputs = [
            f"passage: {text}"
            for text in texts
        ]

        return self.model.encode(
            inputs,
            normalize_embeddings=True
        )

    def embed_query(self, query: str):

        return self.model.encode(
            [f"query: {query}"],
            normalize_embeddings=True
        )[0]


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Load the embedding model once and share it across RAG components."""

    return EmbeddingService()
