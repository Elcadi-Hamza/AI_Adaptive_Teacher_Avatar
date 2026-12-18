from app.knowledge.vector_store import VectorStore

store = VectorStore()

chunks = [
    {
        "text": "Une équation du premier degré contient une inconnue.",
        "metadata": {
            "source": "algebra.pdf",
            "page": 1
        }
    }
]

store.add_chunks(chunks)

print("Chunks indexed successfully!")

store.close()