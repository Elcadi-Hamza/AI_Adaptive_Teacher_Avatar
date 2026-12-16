from pathlib import Path
from uuid import uuid4

from qdrant_client import QdrantClient, models

from app.config.settings import settings
from app.knowledge.embeddings import EmbeddingService


class VectorStore:

    def __init__(self):

        Path(settings.qdrant_path).parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.client = QdrantClient(
            path=settings.qdrant_path
        )

        self.embedding_service = EmbeddingService()

        self.collection = settings.qdrant_collection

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

            points.append(
                models.PointStruct(
                    id=str(uuid4()),
                    vector=vector.tolist(),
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