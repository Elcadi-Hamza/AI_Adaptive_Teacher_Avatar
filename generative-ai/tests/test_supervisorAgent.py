from app.agents.supervisor import SupervisorAgent

supervisor = SupervisorAgent()

questions = [
    "Explique-moi 2x + 6 = 14",
    "Que signifie une équation ?",
    "Donne-moi un exercice de niveau débutant",
    "Je n'ai pas compris la deuxième étape",
    "Est-ce que ma réponse x = 4 est correcte ?"
]

for question in questions:

    decision = supervisor.decide(question)

    print(question)
    print(decision.model_dump())
    print("-" * 50)