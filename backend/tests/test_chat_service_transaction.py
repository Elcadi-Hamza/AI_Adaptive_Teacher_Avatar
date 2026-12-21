import asyncio
from types import SimpleNamespace

from app.services import chat_service


def test_handle_chat_commits_before_waiting_for_p2(monkeypatch):
    events = []

    class FakeSession:
        def commit(self):
            events.append("commit")

    async def fake_perceive(_):
        return "question", "", None

    async def fake_run_workflow(_):
        assert events == ["commit"]
        events.append("p2")
        return {}

    async def run_in_threadpool(func, *args):
        return func(*args)

    monkeypatch.setattr(chat_service, "_perceive", fake_perceive)
    monkeypatch.setattr(
        chat_service,
        "_prepare",
        lambda *args: SimpleNamespace(
            warnings=[],
            intent="chat",
            p2_payload={},
        ),
    )
    monkeypatch.setattr(
        chat_service,
        "_finalize",
        lambda *args: (events.append("finalize") or SimpleNamespace()),
    )
    monkeypatch.setattr(chat_service, "run_in_threadpool", run_in_threadpool)
    monkeypatch.setattr(chat_service.p2_client, "run_workflow", fake_run_workflow)

    response = asyncio.run(
        chat_service.handle_chat(
            FakeSession(),
            chat_service.ChatInput(student_id="student-1", message="question"),
        )
    )

    assert response.perception is None
    assert events == ["commit", "p2", "finalize"]
