from types import SimpleNamespace
from app.agents import conversation_agent
from app.graph.workflow import teacher_graph


def test_direct_conversation(monkeypatch):
    calls = []
    def chat(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(message=SimpleNamespace(content='{"speech":"Très bien, merci !"}'))
    monkeypatch.setattr(conversation_agent.ollama, "chat", chat)
    result = teacher_graph.invoke({"question": "Ça va ?", "classroom_action": "conversation",
        "history": [{"role": "user", "content": "Bonjour"}], "last_score": 80})
    assert len(calls) == 1
    assert calls[0]["messages"][-2]["content"] == "Bonjour"
    assert result["steps"][0]["speech"] == "Très bien, merci !"
    assert not result.get("progress_record") and not result.get("exercise")


def test_supervisor_conversation(monkeypatch):
    answers = iter(['{"intent":"conversation","required_agents":["conversation"],'
                    '"reasoning":"dialogue","requires_math_verification":false}',
                    '{"speech":"On peut faire une pause."}'])
    def chat(**kwargs):
        return SimpleNamespace(message=SimpleNamespace(content=next(answers)))
    monkeypatch.setattr(conversation_agent.ollama, "chat", chat)
    result = teacher_graph.invoke({"question": "Je suis fatigué."})
    assert result["steps"][0]["speech"] == "On peut faire une pause."


def test_unavailable_ollama(monkeypatch):
    def offline(**kwargs):
        raise ConnectionError()
    monkeypatch.setattr(conversation_agent.ollama, "chat", offline)
    result = teacher_graph.invoke({"question": "Bonjour", "classroom_action": "conversation"})
    assert result["error_code"] == "conversation_failed"
    assert not result.get("steps")


def test_clarification_uses_last_lesson(monkeypatch):
    from app.graph import workflow
    received = {}

    def teach(**kwargs):
        received.update(kwargs)
        return SimpleNamespace(model_dump=lambda: {"explanation": "On divise les deux membres."})

    monkeypatch.setattr(workflow.teacher, "teach", teach)
    result = teacher_graph.invoke(dict(question="Pourquoi diviser ?", classroom_action="clarify",
        equation="2x+6=14", lesson={"explanation":"Soustraire six"}, verified_solution="4",
        verified_steps=[{"description":"Diviser par deux"}]))
    assert result["intent"] == "clarify"
    assert "Soustraire six" in received["question"] and "Diviser par deux" in received["question"]
    assert received["equation"] == "2x+6=14" and received["verified_solution"] == "4"
