"""Exercise, grade and retry using the same API as Angular, isolated from Neon."""
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database.base import Base
from app.database.session import get_db
from app.services import p2_client


def test_quiz_library(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + (tmp_path / "class.db").as_posix())
    Base.metadata.create_all(engine)
    make_session = sessionmaker(engine)
    actions = []

    def db():
        with make_session() as session:
            yield session

    async def workflow(payload):
        actions.append(payload["classroom_action"])
        if len(actions) == 1:
            return {"exercise": {"equation_latex": "2x+6=14", "difficulty": "beginner"}}
        return None

    monkeypatch.setitem(app.dependency_overrides, get_db, db)
    monkeypatch.setattr(p2_client, "run_workflow", workflow)
    with TestClient(app) as client:
        for name in ["alice", "bob"]:
            assert client.post("/api/students/", json=dict(
                external_id=name, username=name, email=name+"@example.org")).status_code == 201
        sid = client.post("/api/sessions", json={"student_id":"alice"}).json()["session_id"]
        context = dict(student_id="alice", session_id=sid)
        assert client.post("/api/chat", json=dict(**context,
            classroom_action="generate_exercise", message="Nouvel exercice")).is_success
        url = "/api/quiz/library/alice"
        paper = client.get(url).json()[0]
        assert paper["mark"] is None
        assert not client.get("/api/quiz/library/bob").json()
        question = paper["questions"][0]
        assert len(set(question["options"])) == 4 and "4" in question["options"]
        for answer, score in [("9", 0), ("4", 100)]:
            r = client.post("/api/chat", json=dict(**context, message="Corrige",
                question_id=question["question_id"], equation="x=9", student_answer=answer))
            assert r.json()["evaluation"]["score"] == score
            updated = client.get(url).json()[0]
            assert updated["mark"] == score and updated["answered"] == 1
            assert updated["questions"][0]["last_answer"] == answer
        assert actions == ["generate_exercise", "evaluate_answer", "evaluate_answer"]
    engine.dispose()
