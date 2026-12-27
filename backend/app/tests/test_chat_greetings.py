import asyncio
from types import SimpleNamespace

from app.services import chat_service


def test_greeting_is_detected_without_matching_general_chat():
    assert chat_service._is_greeting("Bonjour !")
    assert chat_service._is_greeting("Salut professeur")
    assert not chat_service._is_greeting("Bonjour, peux-tu expliquer une équation ?")


def test_greeting_reaches_p2(monkeypatch):
    events = []

    class FakeSession:
        def commit(self):
            events.append("commit")

    async def fake_perceive(_):
        return "bonjour", "", None

    async def run_in_threadpool(func, *args):
        return func(*args)

    def fake_finalize(_db, _ctx, p2_raw, _warnings):
        assert p2_raw == {"intent": "conversation"}
        events.append("reply")
        return SimpleNamespace(perception=None)

    monkeypatch.setattr(chat_service, "_perceive", fake_perceive)
    monkeypatch.setattr(
        chat_service,
        "_prepare",
        lambda *_: SimpleNamespace(
            intent="greeting",
            warnings=[],
            p2_payload={},
        ),
    )
    monkeypatch.setattr(chat_service, "_finalize", fake_finalize)
    monkeypatch.setattr(chat_service, "run_in_threadpool", run_in_threadpool)

    async def conversation(_):
        events.append("p2")
        return {"intent": "conversation"}

    monkeypatch.setattr(chat_service.p2_client, "run_workflow", conversation)

    response = asyncio.run(
        chat_service.handle_chat(
            FakeSession(),
            chat_service.ChatInput(student_id="student-1", message="bonjour"),
        )
    )

    assert response.perception is None
    assert events == ["commit", "p2", "reply"]


def test_small_talk_and_local_fallback():
    from app.services.local_teacher import build_response
    for message in ["Bonjour", "ca va ?", "Ça va ?", "Salut, ça va ?", "Merci", "Au revoir"]:
        assert chat_service._is_greeting(message)
        step = build_response({"intent_hint": "greeting", "user_question": message})["steps"][0]
        assert step["speech"] and "photo" not in step["speech"]
    assert not chat_service._is_greeting("Bonjour, résous 2x=4")
    assert not chat_service._is_greeting("Salut, donne-moi un exercice")


def test_session_memory_and_no_grade(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.main import app
    from app.database.base import Base
    from app.database.session import get_db
    engine = create_engine("sqlite:///" + (tmp_path/"talk.db").as_posix())
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    seen = []

    def db():
        with sessions() as session:
            yield session

    async def workflow(payload):
        seen.append(payload)
        return {"intent": "conversation", "steps": [{"speech": "Salut !", "gesture": "nod"}]}

    monkeypatch.setitem(app.dependency_overrides, get_db, db)
    monkeypatch.setattr(chat_service.p2_client, "run_workflow", workflow)
    with TestClient(app) as client:
        client.post("/api/students/", json=dict(external_id="alice",username="alice",email="a@example.org"))
        for sid, message in [(1,"Bonjour"), (1,"ça va ?"), (2,"Bonjour")]:
            reply = client.post("/api/chat",json=dict(student_id="alice",session_id=sid,message=message)).json()
            assert reply["source"] == "p2" and reply["progress"] is None
            assert seen[-1]["classroom_action"] == "conversation"
        assert len(seen[1]["history"]) == 2
        assert seen[2]["history"] == []
    engine.dispose()


def test_lesson_followup(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.main import app
    from app.database.base import Base
    from app.database.session import get_db
    engine = create_engine("sqlite:///" + (tmp_path/"lesson.db").as_posix())
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    seen = []

    def db():
        with sessions() as session:
            yield session

    async def workflow(payload):
        seen.append(payload)
        return None

    monkeypatch.setitem(app.dependency_overrides, get_db, db)
    monkeypatch.setattr(chat_service.p2_client, "run_workflow", workflow)
    with TestClient(app) as c:
        c.post("/api/students/", json=dict(external_id="alice",username="alice",email="a@example.org"))

        def ask(message, sid=1):
            result = c.post("/api/chat",json=dict(student_id="alice",session_id=sid,message=message))
            assert result.is_success, result.text
            return result.json()

        ask("Résous 2x+6=14")
        ask("Merci")
        answer = ask("J’ai pas compris, ré-explique")
        assert answer["math"]["solutions"] == ["4"]
        assert seen[-1]["classroom_action"] == "clarify"
        assert seen[-1]["lesson"]["board"] and seen[-1]["verified_steps"]
        assert answer["progress"] is None
        assert "inverse" in ask("Pourquoi tu as divisé par 2 ?")["steps"][0]["speech"]
        assert ask("Réexplique", 2)["math"] is None
        assert ask("Donne-moi un exercice similaire")["exercise"]
        assert seen[-1]["equation"] == "2x+6=14"
        assert seen[-1]["classroom_action"] == "generate_exercise"
    engine.dispose()
