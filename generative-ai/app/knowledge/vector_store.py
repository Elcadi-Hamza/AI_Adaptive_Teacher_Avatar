from pathlib import Path
from uuid import uuid4

from qdrant_client import QdrantClient, models

from app.config.settings import settings
from app.knowledge.embeddings import EmbeddingService, get_embedding_service


class VectorStore:

    def __init__(
        self,
        qdrant_path: str | Path | None = None,
        collection: str | None = None,
        embedding_service: EmbeddingService | None = None,
    ):

        self.path = Path(qdrant_path or settings.qdrant_path)
        self.path.mkdir(
            parents=True,
            exist_ok=True
        )

        self.client = QdrantClient(
            path=str(self.path)
        )

        self.embedding_service = (
            embedding_service or get_embedding_service()
        )

        self.collection = collection or settings.qdrant_collection

        if not self.client.collection_exists(self.collection):

            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=384,
                    distance=models.Distance.COSINE
                )
            )

    def close(self):
        self.client.close()

    def add_chunks(self, chunks: list[dict]):

        if not chunks:
            return

        texts = [chunk["text"] for chunk in chunks]

        vectors = self.embedding_service.embed_documents(texts)

        points = []

        for chunk, vector in zip(chunks, vectors):

            vector_list = (
                vector.tolist()
                if hasattr(vector, "tolist")
                else list(vector)
            )

            points.append(
                models.PointStruct(
                    id=str(uuid4()),
                    vector=vector_list,
                    payload={
                        "text": chunk["text"],
                        **chunk["metadata"]
                    }
                )
            )

        self.client.upsert(
            collection_name=self.collection,
            points=points
        )
