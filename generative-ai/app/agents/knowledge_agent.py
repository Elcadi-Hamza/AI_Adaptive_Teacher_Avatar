from app.knowledge.retriever import KnowledgeRetriever


class KnowledgeAgent:

    def __init__(self, retriever: KnowledgeRetriever | None = None):

        self.retriever = retriever or KnowledgeRetriever()

    def retrieve_knowledge(self, question: str):

        if not isinstance(question, str) or not question.strip():
            return {
                "found": False,
                "documents": [],
                "message": "Question vide."
            }

        results = self.retriever.search(question)

        if not results:
            return {
                "found": False,
                "documents": [],
                "message": "Aucune source pertinente trouvée."
            }

        documents = []
        for result in results:
            documents.append({
                "text": str(result["text"]),
                "source": result.get("source") or "document inconnu",
                "page": result.get("page"),
                "score": (
                    float(result["score"])
                    if result.get("score") is not None
                    else None
                )
            })

        return {
            "found": True,
            "documents": documents,
            "message": ""
        }
