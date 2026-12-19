from pathlib import Path

import pymupdf
import pytest

from app.config.settings import PROJECT_ROOT, Settings
from app.knowledge.embeddings import get_embedding_service
from app.knowledge.loader import load_pdf, normalize_text
from app.knowledge.retriever import KnowledgeRetriever
from app.knowledge.vector_store import VectorStore
import app.knowledge.embeddings as embeddings_module


def test_relative_settings_paths_are_resolved_from_project_root():

    custom = Settings(
        _env_file=None,
        qdrant_path="./data/processed/qdrant"
    )

    assert Path(custom.qdrant_path) == (
        PROJECT_ROOT / "data" / "processed" / "qdrant"
    )
    assert Path(custom.courses_path).is_absolute()
    assert Path(custom.metadata_path).is_absolute()


def test_absolute_settings_path_is_preserved(tmp_path):

    absolute_path = tmp_path / "custom_qdrant"

    custom = Settings(
        _env_file=None,
        qdrant_path=str(absolute_path)
    )

    assert Path(custom.qdrant_path) == absolute_path


def test_embedding_service_is_loaded_once(monkeypatch):

    created = []

    class DummyEmbeddingService:
        def __init__(self):
            created.append(self)

    monkeypatch.setattr(
        embeddings_module,
        "EmbeddingService",
        DummyEmbeddingService
    )
    get_embedding_service.cache_clear()

    try:
        first = get_embedding_service()
        second = get_embedding_service()
    finally:
        get_embedding_service.cache_clear()

    assert first is second
    assert len(created) == 1


def test_load_pdf_returns_pages_with_metadata(tmp_path):

    pdf_path = tmp_path / "sample.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Equation 2x + 6 = 14")
    document.save(pdf_path)
    document.close()

    pages = load_pdf(str(pdf_path))

    assert len(pages) == 1
    assert "Equation 2x + 6 = 14" in pages[0]["text"]
    assert pages[0]["metadata"] == {
        "source": "sample.pdf",
        "page": 1,
        "file_path": str(pdf_path)
    }


def test_load_pdf_raises_when_file_is_missing(tmp_path):

    with pytest.raises(FileNotFoundError):
        load_pdf(str(tmp_path / "missing.pdf"))


def test_normalize_text_converts_mathematical_unicode_letters():

    raw = "Résoudre 3𝑥+ 2 = 7𝑥+ 1\u00a0!"

    assert normalize_text(raw) == "Résoudre 3x+ 2 = 7x+ 1 !"


def test_vector_store_and_retriever_share_embedding_service(
    tmp_path,
    fake_embeddings
):

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="test_collection",
        embedding_service=fake_embeddings
    )

    try:
        store.add_chunks([
            {
                "text": "isoler l'inconnue dans une equation",
                "metadata": {
                    "source": "course.pdf",
                    "page": 2
                }
            }
        ])

        retriever = KnowledgeRetriever(store=store, score_threshold=0.0)
        results = retriever.search("isoler l'inconnue")

        assert retriever.embeddings is fake_embeddings
        assert retriever.store is store
        assert results[0]["source"] == "course.pdf"
        assert results[0]["page"] == 2
        assert results[0]["text"] == "isoler l'inconnue dans une equation"
    finally:
        store.close()
