import unicodedata
from pathlib import Path

import pymupdf


def normalize_text(text: str) -> str:
    """Normalize PDF text while keeping its line structure."""

    normalized = unicodedata.normalize("NFKC", text)
    return normalized.replace("\u00a0", " ").strip()


def load_pdf(pdf_path: str) -> list[dict]:

    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(pdf_path)

    document = pymupdf.open(path)

    pages = []

    try:
        for page_number, page in enumerate(document, start=1):

            text = normalize_text(page.get_text("text"))

            if not text:
                continue

            pages.append({
                "text": text,
                "metadata": {
                    "source": path.name,
                    "page": page_number,
                    "file_path": str(path)
                }
            })
    finally:
        document.close()

    return pages
