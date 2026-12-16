from app.config.settings import settings
from app.knowledge.embeddings import EmbeddingService
from app.knowledge.vector_store import VectorStore


class KnowledgeRetriever:

    def __init__(self):

        self.store = VectorStore()
        self.embeddings = EmbeddingService()

    def search(self, question: str, top_k: int | None = None):

        query_vector = self.embeddings.embed_query(question)

        results = self.store.client.query_points(
            collection_name=self.store.collection,
            query=query_vector.tolist(),
            limit=top_k or settings.top_k,
            with_payload=True
        ).points

        return [
            {
                "text": result.payload["text"],
                "source": (
                    result.payload.get("metadata") or result.payload
                ).get("source"),
                "page": (
                    result.payload.get("metadata") or result.payload
                ).get("page"),
                "score": result.score
            }
            for result in results
        ]