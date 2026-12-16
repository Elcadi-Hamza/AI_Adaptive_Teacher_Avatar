from app.agents.teacher_agent import TeacherAgent

agent = TeacherAgent()

documents = [
    {
        "text": "Pour résoudre une équation, on effectue la même opération sur les deux membres.",
        "source": "equations.pdf",
        "page": 3,
        "score": 0.91
    }
]

response = agent.teach(
    question="Explique-moi comment résoudre cette équation.",
    equation="2x + 6 = 14",
    verified_solution="x = 4",
    student_level="beginner",
    retrieved_documents=documents
)

print(response.model_dump_json(indent=2))