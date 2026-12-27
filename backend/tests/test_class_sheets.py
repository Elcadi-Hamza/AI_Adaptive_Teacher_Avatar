from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database.base import Base
from app.database.session import get_db
from app.services import p2_client, math_service
from app.services.chat_service import sheet_size


def test_class_sheets(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + (tmp_path / "sheets.db").as_posix())
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)

    def db():
        with sessions() as session:
            yield session

    async def workflow(payload):
        assert payload["classroom_action"] == "evaluate_answer"
        return None

    monkeypatch.setitem(app.dependency_overrides, get_db, db)
    monkeypatch.setattr(p2_client, "run_workflow", workflow)
    with TestClient(app) as client:
        client.post("/api/students/", json=dict(external_id="sam", username="sam", email="sam@example.org"))
        def ask(message, **kwargs):
            return client.post("/api/chat", json=dict(student_id="sam", message=message, **kwargs))
        for text in ["Qui a gagné la coupe du monde ?", "Bonjour, quelle est la capitale de la France ?", "Écris un poème sur la plage"]:
            assert ask(text).json()["intent"] == "out_of_scope"
        assert ask("Je veux 11 exercices").status_code == 422
        response = ask("Je veux trois exercices adaptés à mon niveau").json()
        assert "Débutant" in response["steps"][0]["speech"]
        library = "/api/quiz/library/sam"
        papers = client.get(library).json()
        assert len(papers) == 1
        questions = papers[0]["questions"]
        assert len({q["equation"] for q in questions}) == 3
        for q in questions:
            answer = math_service.solve_equation(q["equation"])["solutions"][0]
            assert ask("Corrige", question_id=q["question_id"], student_answer=answer).json()["evaluation"]["correct"]
        assert client.get(library).json()[0]["mark"] == 100
        level = client.get("/api/quiz/level/sam").json()
        sheet = ask("Génère 3 exercices du second degré").json()
        assert sheet["exercise"]["difficulty"] == level["code"]
        assert "100 sur 100" in sheet["steps"][0]["speech"]
        assert len(client.get(library).json()) == 2
        assert all(math_service.solve_equation(q["equation"])["equation_type"] == "quadratic"
                   for q in sheet["exercise"]["questions"])
    assert sheet_size("Donne-moi plusieurs exercices") == 3
