from app.knowledge.embeddings import EmbeddingService

service = EmbeddingService()

documents = [
    "Une équation est une égalité contenant une inconnue.",
    "Pour isoler x, on effectue les mêmes opérations des deux côtés.",
]

vectors = service.embed_documents(documents)

query = service.embed_query(
    "Comment trouver la valeur de x ?"
)

print("Document vectors:", vectors.shape)
print("Query vector:", query.shape)