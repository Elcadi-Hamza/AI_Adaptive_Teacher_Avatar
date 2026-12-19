import json

import pymupdf
import pytest

from app.knowledge.ingestion import ingest_courses, load_sources_metadata
from app.knowledge.vector_store import VectorStore


def create_pdf(path, page_texts):

    document = pymupdf.open()
    for text in page_texts:
        page = document.new_page()
        page.insert_textbox(
            pymupdf.Rect(50, 50, 550, 800),
            text,
            fontsize=10
        )
    document.save(path)
    document.close()


def test_vector_store_upsert_is_idempotent(tmp_path, fake_embeddings):

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="idempotent",
        embedding_service=fake_embeddings
    )

    chunks = [
        {
            "text": "premier passage sur les equations",
            "metadata": {
                "source": "a.pdf",
                "page": 1,
                "chunk_index": 0
            }
        },
        {
            "text": "second passage sur les equations",
            "metadata": {
                "source": "a.pdf",
                "page": 1,
                "chunk_index": 1
            }
        }
    ]

    try:
        store.add_chunks(chunks)
        store.add_chunks(chunks)
        assert store.count_points() == 2
    finally:
        store.close()


def test_vector_store_deletes_only_requested_source(
    tmp_path,
    fake_embeddings
):

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="delete_by_source",
        embedding_service=fake_embeddings
    )

    try:
        store.add_chunks([
            {
                "text": "passage a",
                "metadata": {"source": "a.pdf", "page": 1, "chunk_index": 0}
            },
            {
                "text": "passage b",
                "metadata": {"source": "b.pdf", "page": 1, "chunk_index": 0}
            }
        ])

        store.delete_by_source("a.pdf")

        assert store.count_points() == 1
        points, _ = store.client.scroll(
            collection_name=store.collection,
            with_payload=True
        )
        assert points[0].payload["source"] == "b.pdf"
    finally:
        store.close()


def test_vector_store_reset_collection(tmp_path, fake_embeddings):

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="reset",
        embedding_service=fake_embeddings
    )

    try:
        store.add_chunks([
            {
                "text": "passage",
                "metadata": {"source": "a.pdf", "page": 1, "chunk_index": 0}
            }
        ])
        store.reset_collection()
        assert store.count_points() == 0
    finally:
        store.close()


def test_ingest_courses_is_idempotent_and_enriches_metadata(
    tmp_path,
    fake_embeddings
):

    courses_dir = tmp_path / "courses"
    courses_dir.mkdir()
    create_pdf(
        courses_dir / "first.pdf",
        ["Une equation du premier degre contient une inconnue x."]
    )
    create_pdf(
        courses_dir / "second.pdf",
        ["Resoudre une equation consiste a isoler l'inconnue."]
    )

    metadata_path = tmp_path / "sources.json"
    metadata_path.write_text(
        json.dumps({
            "documents": [
                {
                    "file": "first.pdf",
                    "title": "Premier cours",
                    "concept": "equations",
                    "level": "beginner",
                    "language": "fr"
                },
                {
                    "file": "second.pdf",
                    "title": "Deuxieme cours",
                    "concept": "resolution",
                    "level": "intermediate",
                    "language": "fr"
                }
            ]
        }),
        encoding="utf-8"
    )

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="ingestion",
        embedding_service=fake_embeddings
    )

    try:
        first_stats = ingest_courses(
            courses_path=courses_dir,
            metadata_path=metadata_path,
            vector_store=store
        )
        assert first_stats["documents"] == 2
        assert first_stats["chunks"] == 2
        assert store.count_points() == 2

        second_stats = ingest_courses(
            courses_path=courses_dir,
            metadata_path=metadata_path,
            vector_store=store
        )
        assert second_stats["chunks"] == 2
        assert store.count_points() == 2

        points, _ = store.client.scroll(
            collection_name=store.collection,
            with_payload=True
        )
        payloads = {point.payload["source"]: point.payload for point in points}

        assert payloads["first.pdf"]["title"] == "Premier cours"
        assert payloads["first.pdf"]["concept"] == "equations"
        assert payloads["first.pdf"]["level"] == "beginner"
        assert payloads["first.pdf"]["language"] == "fr"
        assert payloads["first.pdf"]["chunk_index"] == 0
        assert payloads["first.pdf"]["page"] == 1
        assert payloads["second.pdf"]["title"] == "Deuxieme cours"
    finally:
        store.close()


def test_load_sources_metadata_returns_empty_map_when_missing(tmp_path):

    assert load_sources_metadata(tmp_path / "missing.json") == {}


def test_load_sources_metadata_rejects_invalid_json(tmp_path):

    metadata_path = tmp_path / "sources.json"
    metadata_path.write_text("{invalid", encoding="utf-8")

    with pytest.raises(ValueError):
        load_sources_metadata(metadata_path)


def test_load_sources_metadata_rejects_invalid_documents_shape(tmp_path):

    metadata_path = tmp_path / "sources.json"
    metadata_path.write_text(
        json.dumps({"documents": "not-a-list"}),
        encoding="utf-8"
    )

    with pytest.raises(ValueError):
        load_sources_metadata(metadata_path)
