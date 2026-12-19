from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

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
            self._create_collection()

    def _create_collection(self):
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=models.VectorParams(
                size=384,
                distance=models.Distance.COSINE
            )
        )

    def close(self):
        self.client.close()

    def reset_collection(self):
        if not self.client.collection_exists(self.collection):
            self._create_collection()
            return
        self.client.delete(
            collection_name=self.collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(must=[])
            )
        )

    def count_points(self) -> int:
        return self.client.count(
            collection_name=self.collection,
            exact=True
        ).count

    def delete_by_source(self, source: str):
        self.client.delete(
            collection_name=self.collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="source",
                            match=models.MatchValue(value=source)
                        )
                    ]
                )
            )
        )

    @staticmethod
    def _chunk_point_id(chunk: dict, position: int) -> str:
        metadata = chunk.get("metadata", {})
        key = "|".join([
            str(metadata.get("source", "")),
            str(metadata.get("page", "")),
            str(metadata.get("chunk_index", position)),
            chunk["text"]
        ])
        return str(uuid5(NAMESPACE_URL, key))

    def add_chunks(self, chunks: list[dict]):

        if not chunks:
            return

        texts = [chunk["text"] for chunk in chunks]

        vectors = self.embedding_service.embed_documents(texts)

        points = []

        for position, (chunk, vector) in enumerate(zip(chunks, vectors)):

            vector_list = (
                vector.tolist()
                if hasattr(vector, "tolist")
                else list(vector)
            )

            points.append(
                models.PointStruct(
                    id=self._chunk_point_id(chunk, position),
                    vector=vector_list,
                    payload={
                        "text": chunk["text"],
                        **chunk.get("metadata", {})
                    }
                )
            )

        self.client.upsert(
            collection_name=self.collection,
            points=points
        )
