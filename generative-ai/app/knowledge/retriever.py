from app.config.settings import settings
from app.knowledge.embeddings import EmbeddingService, get_embedding_service
from app.knowledge.vector_store import VectorStore


class KnowledgeRetriever:

    def __init__(
        self,
        store: VectorStore | None = None,
        embedding_service: EmbeddingService | None = None,
    ):

        if store is not None:
            self.store = store
            self.embeddings = (
                embedding_service or store.embedding_service
            )
        else:
            self.embeddings = (
                embedding_service or get_embedding_service()
            )
            self.store = VectorStore(
                embedding_service=self.embeddings
            )

    def search(self, question: str, top_k: int | None = None):

        query_vector = self.embeddings.embed_query(question)
        vector_list = (
            query_vector.tolist()
            if hasattr(query_vector, "tolist")
            else list(query_vector)
        )

        results = self.store.client.query_points(
            collection_name=self.store.collection,
            query=vector_list,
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
