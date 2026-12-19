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

        words = page.get("text", "").split()

        if not words:
            continue

        base_metadata = page.get("metadata", {})
        chunk_index = 0
        start = 0

        while start < len(words):

            end = min(start + chunk_size, len(words))
            content = " ".join(words[start:end])

            if content.strip():

                metadata = base_metadata.copy()
                metadata["chunk_index"] = chunk_index

                chunks.append({
                    "text": content,
                    "metadata": metadata
                })
                chunk_index += 1

            if end >= len(words):
                break

            start += step

    return chunks
