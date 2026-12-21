import app.graph.workflow as workflow
import app.main as workflow_api
from fastapi.testclient import TestClient


def test_workflow_api_injects_knowledge_agent_at_startup(monkeypatch):
    class FakeStore:
        closed = False

        def close(self):
            self.closed = True

    class FakeKnowledgeAgent:
        def __init__(self):
            self.retriever = type(
                "FakeRetriever",
                (),
                {"store": FakeStore()},
            )()

    knowledge_agent = FakeKnowledgeAgent()

    class FakeGraph:
        def invoke(self, state):
            assert workflow.knowledge_agent is knowledge_agent
            return {**state, "knowledge_status": "found"}

    monkeypatch.setattr(workflow, "knowledge_agent", None)
    monkeypatch.setattr(
        workflow_api,
        "create_knowledge_agent",
        lambda: knowledge_agent,
    )
    monkeypatch.setattr(workflow_api, "teacher_graph", FakeGraph())

    with TestClient(workflow_api.app) as client:
        response = client.post(
            "/workflow/run",
            json={"question": "What is an equation?"},
        )

    assert response.status_code == 200
    assert response.json()["knowledge_status"] == "found"
    assert knowledge_agent.retriever.store.closed


def test_workflow_api_rejects_missing_question(monkeypatch):
    class FakeStore:
        def close(self):
            pass

    class FakeKnowledgeAgent:
        def __init__(self):
            self.retriever = type(
                "FakeRetriever",
                (),
                {"store": FakeStore()},
            )()

    class FakeGraph:
        def invoke(self, state):
            raise AssertionError(f"Unexpected graph invocation: {state}")

    monkeypatch.setattr(workflow, "knowledge_agent", None)
    monkeypatch.setattr(
        workflow_api,
        "create_knowledge_agent",
        FakeKnowledgeAgent,
    )
    monkeypatch.setattr(workflow_api, "teacher_graph", FakeGraph())

    with TestClient(workflow_api.app) as client:
        response = client.post("/workflow/run", json={"question": "   "})

    assert response.status_code == 422
