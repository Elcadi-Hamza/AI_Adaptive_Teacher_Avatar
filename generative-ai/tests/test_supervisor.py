import json
from types import SimpleNamespace

import pytest

import app.agents.supervisor as supervisor_module
from app.agents.supervisor import SupervisorAgent, SupervisorError


def fake_response(payload):
    return SimpleNamespace(
        message=SimpleNamespace(content=json.dumps(payload))
    )


@pytest.mark.parametrize(
    ("intent", "required_agents"),
    [
        ("explain", ["knowledge", "teacher"]),
        ("search_knowledge", ["knowledge"]),
        ("generate_exercise", ["teacher"]),
        ("clarify", ["knowledge", "teacher"]),
        ("evaluate_answer", []),
    ],
)
def test_supervisor_accepts_authorized_intentions(
    monkeypatch,
    intent,
    required_agents,
):
    monkeypatch.setattr(
        supervisor_module.ollama,
        "chat",
        lambda **_: fake_response(
            {
                "intent": intent,
                "reasoning": "test",
                "required_agents": required_agents,
                "requires_math_verification": intent == "evaluate_answer",
            }
        ),
    )

    decision = SupervisorAgent().decide("test question")

    assert decision.intent == intent
    assert decision.required_agents == required_agents


def test_supervisor_rejects_unauthorized_agent(monkeypatch):
    monkeypatch.setattr(
        supervisor_module.ollama,
        "chat",
        lambda **_: fake_response(
            {
                "intent": "search_knowledge",
                "reasoning": "test",
                "required_agents": ["teacher"],
                "requires_math_verification": False,
            }
        ),
    )

    with pytest.raises(SupervisorError, match="Unauthorized"):
        SupervisorAgent().decide("test question")


def test_supervisor_rejects_invalid_llm_json(monkeypatch):
    monkeypatch.setattr(
        supervisor_module.ollama,
        "chat",
        lambda **_: SimpleNamespace(
            message=SimpleNamespace(content="not-json")
        ),
    )

    with pytest.raises(SupervisorError, match="invalid decision"):
        SupervisorAgent().decide("test question")


def test_supervisor_wraps_ollama_errors(monkeypatch):
    def fail(**_):
        raise ConnectionError("ollama unavailable")

    monkeypatch.setattr(supervisor_module.ollama, "chat", fail)

    with pytest.raises(SupervisorError, match="LLM call failed"):
        SupervisorAgent().decide("test question")
