def chunk_pages(
    pages: list[dict],
    chunk_size: int = 500,
    overlap: int = 80
) -> list[dict]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    chunks = []

    step = chunk_size - overlap

    for page in pages:

        words = page["text"].split()

        for start in range(0, len(words), step):

            content = " ".join(
                words[start:start + chunk_size]
            )

            if not content.strip():
                continue

            chunks.append({
                "text": content,
                "metadata": page["metadata"].copy()
            })

    return chunks