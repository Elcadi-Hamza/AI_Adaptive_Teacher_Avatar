import pytest

from app.knowledge.chunker import chunk_pages


def make_page(number_of_words: int, source: str = "course.pdf", page: int = 1):
    return {
        "text": " ".join(f"mot{index}" for index in range(number_of_words)),
        "metadata": {
            "source": source,
            "page": page,
            "file_path": f"/courses/{source}"
        }
    }


def test_chunking_does_not_duplicate_the_final_chunk():

    chunks = chunk_pages([make_page(500)], chunk_size=500, overlap=80)

    assert len(chunks) == 1
    assert chunks[0]["text"].split()[0] == "mot0"
    assert chunks[0]["text"].split()[-1] == "mot499"


def test_chunking_slides_windows_with_overlap_and_stops_at_end():

    chunks = chunk_pages([make_page(1200)], chunk_size=500, overlap=80)

    assert len(chunks) == 3
    assert chunks[0]["metadata"]["chunk_index"] == 0
    assert chunks[1]["metadata"]["chunk_index"] == 1
    assert chunks[2]["metadata"]["chunk_index"] == 2

    first_words = chunks[0]["text"].split()
    second_words = chunks[1]["text"].split()
    assert len(first_words) == 500
    assert first_words[420:] == second_words[:80]
    assert chunks[2]["text"].split()[-1] == "mot1199"
    assert chunks[-1]["text"].split().count("mot1199") == 1


def test_chunking_preserves_page_metadata_without_mutating_input():

    page = make_page(30, source="algebra.pdf", page=3)
    original_metadata = page["metadata"].copy()

    chunks = chunk_pages([page], chunk_size=10, overlap=2)

    assert page["metadata"] == original_metadata
    assert all(
        chunk["metadata"]["source"] == "algebra.pdf"
        and chunk["metadata"]["page"] == 3
        for chunk in chunks
    )
    assert [chunk["metadata"]["chunk_index"] for chunk in chunks] == [0, 1, 2, 3]


def test_chunking_resets_chunk_index_per_page_and_skips_empty_pages():

    pages = [
        make_page(12, source="a.pdf", page=1),
        {"text": "   ", "metadata": {"source": "a.pdf", "page": 2}},
        make_page(12, source="a.pdf", page=3),
    ]

    chunks = chunk_pages(pages, chunk_size=10, overlap=2)

    assert len(chunks) == 4
    assert [chunk["metadata"]["chunk_index"] for chunk in chunks] == [0, 1, 0, 1]
    assert [chunk["metadata"]["page"] for chunk in chunks] == [1, 1, 3, 3]


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [(0, 0), (-5, 0), (100, -1), (100, 100), (100, 120)]
)
def test_chunking_rejects_invalid_parameters(chunk_size, overlap):

    with pytest.raises(ValueError):
        chunk_pages([make_page(10)], chunk_size=chunk_size, overlap=overlap)
