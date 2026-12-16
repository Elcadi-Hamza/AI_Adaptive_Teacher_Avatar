from app.knowledge.retriever import KnowledgeRetriever


class KnowledgeAgent:

    def __init__(self):

        self.retriever = KnowledgeRetriever()

    def retrieve_knowledge(self, question: str):

        results = self.retriever.search(question)

        if not results:
            return {
                "found": False,
                "documents": [],
                "message": "Aucune source pertinente trouvée."
            }

        return {
            "found": True,
            "documents": results
        }