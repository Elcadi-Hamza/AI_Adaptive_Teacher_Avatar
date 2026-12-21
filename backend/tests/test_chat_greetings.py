import asyncio
from types import SimpleNamespace

from app.services import chat_service


def test_greeting_is_detected_without_matching_general_chat():
    assert chat_service._is_greeting("Bonjour !")
    assert chat_service._is_greeting("Salut professeur")
    assert not chat_service._is_greeting("Bonjour, peux-tu expliquer une équation ?")


def test_greeting_skips_p2_and_uses_local_response(monkeypatch):
    events = []

    class FakeSession:
        def commit(self):
            events.append("commit")

    async def fake_perceive(_):
        return "bonjour", "", None

    async def run_in_threadpool(func, *args):
        return func(*args)

    def fake_finalize(_db, _ctx, p2_raw, _warnings):
        assert p2_raw is None
        events.append("local_response")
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

    async def fail_if_called(_):
        raise AssertionError("P2 should not receive a greeting-only message.")

    monkeypatch.setattr(chat_service.p2_client, "run_workflow", fail_if_called)

    response = asyncio.run(
        chat_service.handle_chat(
            FakeSession(),
            chat_service.ChatInput(student_id="student-1", message="bonjour"),
        )
    )

    assert response.perception is None
    assert events == ["commit", "local_response"]
