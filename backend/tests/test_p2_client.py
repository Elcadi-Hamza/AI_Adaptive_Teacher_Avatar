import asyncio
import json

import httpx
import pytest

from app.services import p2_client


def _set_http_mode(monkeypatch):
    monkeypatch.setenv("P2_MODE", "http")
    monkeypatch.setenv("P2_BASE_URL", "http://p2.test")
    monkeypatch.setenv("P2_WORKFLOW_PATH", "/workflow/run")
    monkeypatch.setenv("P2_TIMEOUT_S", "10")


def _mock_client(monkeypatch, handler):
    def make_client():
        return httpx.AsyncClient(
            base_url="http://p2.test",
            transport=httpx.MockTransport(handler),
        )

    monkeypatch.setattr(p2_client, "make_client", make_client)


def test_http_mode_posts_wrapped_state_and_returns_p2_json(monkeypatch):
    _set_http_mode(monkeypatch)
    monkeypatch.setenv("P2_REQUEST_WRAP", "input")
    agent_input = {"question": "Define a first-degree equation."}
    p2_result = {
        "intent": "search_knowledge",
        "knowledge_status": "found",
        "retrieved_documents": [],
    }
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=p2_result)

    _mock_client(monkeypatch, handler)

    result = asyncio.run(p2_client.run_workflow(agent_input))

    assert len(requests) == 1
    assert requests[0].method == "POST"
    assert str(requests[0].url) == "http://p2.test/workflow/run"
    assert json.loads(requests[0].content) == {"input": agent_input}
    assert result == p2_result


def test_http_mode_reports_p2_http_errors(monkeypatch):
    _set_http_mode(monkeypatch)

    def handler(_request):
        return httpx.Response(503, json={"detail": "unavailable"})

    _mock_client(monkeypatch, handler)

    with pytest.raises(p2_client.P2Error, match="P2 returned HTTP 503"):
        asyncio.run(p2_client.run_workflow({"question": "Hello"}))


def test_http_mode_reports_timeout(monkeypatch):
    _set_http_mode(monkeypatch)

    def handler(request):
        raise httpx.ReadTimeout("upstream timed out", request=request)

    _mock_client(monkeypatch, handler)

    with pytest.raises(p2_client.P2Error, match="P2 did not answer in time"):
        asyncio.run(p2_client.run_workflow({"question": "Hello"}))


def test_http_mode_reports_invalid_json(monkeypatch):
    _set_http_mode(monkeypatch)

    def handler(_request):
        return httpx.Response(200, content=b"not-json")

    _mock_client(monkeypatch, handler)

    with pytest.raises(p2_client.P2Error, match="P2 returned invalid JSON"):
        asyncio.run(p2_client.run_workflow({"question": "Hello"}))
