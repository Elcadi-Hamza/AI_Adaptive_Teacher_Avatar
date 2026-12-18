from app.knowledge.retriever import KnowledgeRetriever

retriever = KnowledgeRetriever()

results = retriever.search(
    "Comment isoler l'inconnue dans une équation ?"
)

for result in results:

    print("Score:", result["score"])
    print("Source:", result["source"])
    print("Page:", result["page"])
    print("Text:", result["text"])
    print("-" * 40)

retriever.store.close()