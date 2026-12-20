"""Adapter to P2's LangGraph workflow. Configure it with environment variables:

P2_MODE=local   (default) no call, the built-in local teacher answers
P2_MODE=python  import and call P2's function in the same process
                P2_WORKFLOW_IMPORT=workflow:run_workflow   (module:function)
P2_MODE=http    POST the input to a separate P2 service
                P2_BASE_URL=http://127.0.0.1:8002  P2_WORKFLOW_PATH=/workflow/run
                P2_REQUEST_WRAP=   (optional key to wrap the body, e.g. "input")

The input is P2's TeacherState fields (question, equation, student_answer,
skill, concept, difficulty, skill_history, ...). The result is P2's final
state (explanation / exercise / assessment / progress_record /
adaptive_decision); app.services.behavior turns it into avatar steps.
"""
import importlib
import inspect
import os

import httpx
from starlette.concurrency import run_in_threadpool

from app.core import config  # noqa: F401  (makes sure .env is loaded)


class P2Error(Exception):
    pass


def _env(name: str, default: str) -> str:
    return os.getenv(name, default).strip()


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=_env("P2_BASE_URL", "http://127.0.0.1:8002").rstrip("/"),
        timeout=float(_env("P2_TIMEOUT_S", "120")),
    )


def fallback_enabled() -> bool:
    return _env("P2_FALLBACK", "true").lower() not in ("0", "false", "no")


_STATE_KEYS = ("explanation", "exercise", "steps", "progress_record", "intent", "assessment")


def _as_dict(result) -> dict:
    if hasattr(result, "model_dump"):
        result = result.model_dump(mode="json")
    if not isinstance(result, dict):
        raise P2Error("P2 workflow did not return a JSON object.")
    # unwrap {"result": {...}} / {"state": {...}} style envelopes
    if not any(k in result for k in _STATE_KEYS):
        for key in ("result", "state", "data", "output", "final_state"):
            if isinstance(result.get(key), dict):
                return result[key]
    return result


async def run_workflow(agent_input: dict) -> dict | None:
    """Returns P2's result, or None when P2_MODE=local."""
    mode = _env("P2_MODE", "local").lower()

    if mode == "local":
        return None

    if mode == "python":
        target = _env("P2_WORKFLOW_IMPORT", "")
        if ":" not in target:
            raise P2Error("P2_WORKFLOW_IMPORT must look like 'workflow:run_workflow'.")
        module_name, func_name = target.split(":", 1)
        try:
            fn = getattr(importlib.import_module(module_name), func_name)
        except (ImportError, AttributeError) as e:
            raise P2Error(f"Cannot import {target}: {e}")
        try:
            if inspect.iscoroutinefunction(fn):
                result = await fn(agent_input)
            else:
                result = await run_in_threadpool(fn, agent_input)
                if inspect.isawaitable(result):
                    result = await result
        except Exception as e:
            raise P2Error(f"P2 workflow failed: {type(e).__name__}: {e}")
        return _as_dict(result)

    if mode == "http":
        try:
            async with make_client() as client:
                wrap = _env("P2_REQUEST_WRAP", "")        # e.g. "input" -> {"input": {...}}
                body = {wrap: agent_input} if wrap else agent_input
                resp = await client.post(_env("P2_WORKFLOW_PATH", "/workflow/run"), json=body)
        except httpx.TimeoutException:
            raise P2Error("P2 did not answer in time.")
        except httpx.TransportError:
            raise P2Error("P2 service is not reachable.")
        if resp.status_code >= 400:
            raise P2Error(f"P2 returned HTTP {resp.status_code}.")
        try:
            return _as_dict(resp.json())
        except ValueError:
            raise P2Error("P2 returned invalid JSON.")

    raise P2Error(f"Unknown P2_MODE '{mode}'.")