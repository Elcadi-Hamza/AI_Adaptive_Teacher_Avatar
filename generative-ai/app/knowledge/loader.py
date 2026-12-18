
import pymupdf
from pathlib import Path


def load_pdf(pdf_path: str) -> list[dict]:

    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(pdf_path)

    document = pymupdf.open(path)

    pages = []

    for page_number, page in enumerate(document, start=1):

        text = page.get_text("text").strip()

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

    document.close()

    return pages
