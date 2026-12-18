from app.agents.knowledge_agent import KnowledgeAgent

agent = KnowledgeAgent()

result = agent.retrieve_knowledge(
    "Quelles sont les étapes pour résoudre une équation ?"
)

assert "found" in result

print(result)

agent.retriever.store.close()