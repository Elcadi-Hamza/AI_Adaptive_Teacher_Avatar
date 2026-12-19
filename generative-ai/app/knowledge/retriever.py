from app.config.settings import settings
from app.knowledge.embeddings import EmbeddingService, get_embedding_service
from app.knowledge.vector_store import VectorStore


class KnowledgeRetriever:

    def __init__(
        self,
        store: VectorStore | None = None,
        embedding_service: EmbeddingService | None = None,
        score_threshold: float | None = None,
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

        self.score_threshold = (
            settings.retrieval_score_threshold
            if score_threshold is None
            else score_threshold
        )

    def search(
        self,
        question: str,
        top_k: int | None = None,
        score_threshold: float | None = None,
    ):

        if not isinstance(question, str) or not question.strip():
            return []

        threshold = (
            self.score_threshold
            if score_threshold is None
            else score_threshold
        )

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

        documents = []
        seen_texts = set()

        for result in results:

            score = float(result.score)
            if score < threshold:
                continue

            payload = result.payload or {}
            text = payload.get("text")
            if not isinstance(text, str) or not text.strip():
                continue

            normalized_text = " ".join(text.split()).casefold()
            if normalized_text in seen_texts:
                continue
            seen_texts.add(normalized_text)

            metadata = payload.get("metadata")
            if not isinstance(metadata, dict):
                metadata = payload

            documents.append({
                "text": text,
                "source": metadata.get("source"),
                "page": metadata.get("page"),
                "score": score
            })

        documents.sort(key=lambda document: document["score"], reverse=True)
        return documents[:top_k or settings.top_k]
