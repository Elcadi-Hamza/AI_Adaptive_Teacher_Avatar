import json

import httpx
import pytest
from groq import Groq
from app import llm
from app.agents.conversation_agent import Reply


@pytest.mark.parametrize("model,mode", [("openai/gpt-oss-20b", "json_schema"), ("custom","json_object")])
def test_groq(monkeypatch,model,mode):
    def transport(request):
        assert request.url.path == "/openai/v1/chat/completions"
        data = json.loads(request.content)
        assert data["response_format"]["type"] == mode
        assert data["messages"][-1]["content"] == "Salut"
        return httpx.Response(200,json={"id":"test","created":1,"object":"chat.completion",
            "model":model,"choices":[{"index":0,"finish_reason":"stop",
            "message":{"role":"assistant","content":'{"speech":"Bonjour !"}'}}]})
    with Groq(api_key="mock", base_url="https://api.groq.com",
              http_client=httpx.Client(transport=httpx.MockTransport(transport))) as sdk:
        monkeypatch.setattr(llm.settings,"llm_provider","groq")
        monkeypatch.setattr(llm,"client",lambda:sdk)
        result = llm.chat(model=model,messages=[{"role":"user","content":"Salut"}],
                          format=Reply.model_json_schema(),options={})
        assert Reply.model_validate_json(result.message.content).speech == "Bonjour !"


def test_local(monkeypatch):
    import ollama
    monkeypatch.setattr(llm.settings,"llm_provider","ollama")
    monkeypatch.setattr(ollama,"chat",lambda **kwargs: kwargs["model"])
    assert llm.chat(model="llama",messages=[],format={},options={}) == "llama"
