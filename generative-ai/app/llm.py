"""One structured chat interface for P2. No automatic provider switching."""
import json
import logging
from functools import lru_cache
from types import SimpleNamespace

from app.config.settings import settings

log = logging.getLogger(__name__)


def model_name():
    return settings.groq_model if settings.llm_provider == "groq" else settings.ollama_model


@lru_cache(maxsize=1)
def client():
    from groq import Groq
    key = settings.groq_api_key.get_secret_value().strip()
    if not key or key.startswith(("your_", "replace_")):
        raise RuntimeError("Configurer GROQ_API_KEY dans generative-ai/.env")
    return Groq(api_key=key, base_url="https://api.groq.com",
                timeout=settings.groq_timeout, max_retries=0)


def chat(*, model, messages, format, options):
    if settings.llm_provider == "ollama":
        import ollama
        return ollama.chat(model=model, messages=messages, format=format, options=options)
    schema = format
    instruction = ("Return one JSON object matching this schema. Use French for spoken "
                   "text. No markdown fences. JSON schema: " + json.dumps(schema, ensure_ascii=False))
    system = [m["content"] for m in messages if m["role"] == "system"]
    turns = [m for m in messages if m["role"] != "system"]
    params = dict(model=model, temperature=options.get("temperature", 0.2),
                  messages=[{"role": "system", "content": "\n".join(system+[instruction])}, *turns],
                  max_completion_tokens=2048 if schema.get("title") in ("Reply","SupervisorDecision") else 4096)
    if model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
        params["reasoning_effort"] = "low"
        params["response_format"] = {"type": "json_schema", "json_schema": {
            "name": schema.get("title", "Response"), "schema": schema, "strict": False}}
    else:
        params["response_format"] = {"type": "json_object"}
    try:
        response = client().chat.completions.create(**params)
        choice = response.choices[0]
        content = choice.message.content
        if not content or choice.finish_reason == "length":
            raise ValueError("Incomplete JSON")
        json.loads(content)
        # The calling agent performs the final Pydantic validation.
        return SimpleNamespace(message=SimpleNamespace(content=content))
    except Exception as exc:
        log.error("Groq: %s, HTTP %s, model=%s", type(exc).__name__,
                  getattr(exc, "status_code", "-"), model)
        raise RuntimeError("Groq request failed. See P2 log.") from None
