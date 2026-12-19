import argparse
import json
from pathlib import Path

from app.config.settings import settings
from app.knowledge.chunker import chunk_pages
from app.knowledge.loader import load_pdf
from app.knowledge.vector_store import VectorStore


def load_sources_metadata(
    metadata_path: str | Path | None = None
) -> dict[str, dict]:

    path = Path(metadata_path or settings.metadata_path)

    if not path.exists():
        return {}

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid metadata JSON: {path}") from exc

    documents = payload.get("documents", [])
    if not isinstance(documents, list):
        raise ValueError("Metadata 'documents' field must be a list.")

    metadata = {}
    for document in documents:
        if not isinstance(document, dict) or not document.get("file"):
            continue
        metadata[document["file"]] = {
            key: value
            for key, value in document.items()
            if key != "file"
        }
    return metadata


def ingest_courses(
    courses_path: str | Path | None = None,
    metadata_path: str | Path | None = None,
    vector_store: VectorStore | None = None,
    reset: bool = False,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> dict:

    courses_dir = Path(courses_path or settings.courses_path)
    if not courses_dir.exists():
        raise FileNotFoundError(courses_dir)

    store = vector_store or VectorStore()
    should_close_store = vector_store is None
    metadata = load_sources_metadata(metadata_path)

    if reset:
        store.reset_collection()

    stats = {
        "documents": 0,
        "chunks": 0,
        "files": []
    }

    try:
        for pdf_path in sorted(courses_dir.rglob("*.pdf")):

            pages = load_pdf(str(pdf_path))
            chunks = chunk_pages(
                pages,
                chunk_size=chunk_size or settings.chunk_size,
                overlap=(
                    overlap
                    if overlap is not None
                    else settings.chunk_overlap
                )
            )

            document_metadata = metadata.get(pdf_path.name, {})
            for chunk in chunks:
                chunk["metadata"].update(document_metadata)

            store.delete_by_source(pdf_path.name)
            store.add_chunks(chunks)

            stats["documents"] += 1
            stats["chunks"] += len(chunks)
            stats["files"].append({
                "file": pdf_path.name,
                "pages": len(pages),
                "chunks": len(chunks)
            })
    finally:
        if should_close_store:
            store.close()

    return stats


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Ingest course PDFs into the local Qdrant collection."
    )
    parser.add_argument(
        "--courses-path",
        default=None,
        help="Directory containing the course PDF files."
    )
    parser.add_argument(
        "--metadata-path",
        default=None,
        help="Path to the courses metadata JSON file."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and rebuild the Qdrant collection before ingestion."
    )
    args = parser.parse_args()

    stats = ingest_courses(
        courses_path=args.courses_path,
        metadata_path=args.metadata_path,
        reset=args.reset
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
