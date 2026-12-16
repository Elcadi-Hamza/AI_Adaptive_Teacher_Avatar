from app.knowledge.chunker import chunk_pages

pages = [
    {
        "text": " ".join(["equation"] * 1200),
        "metadata": {"source": "test.pdf", "page": 1}
    }
]

chunks = chunk_pages(pages)

print("Number of chunks:", len(chunks))

for chunk in chunks:
    print(len(chunk["text"].split()))