from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, HTTPException

from app.graph.workflow import configure_knowledge_agent, teacher_graph

if TYPE_CHECKING:
    from app.agents.knowledge_agent import KnowledgeAgent


def create_knowledge_agent() -> KnowledgeAgent:
    from app.agents.knowledge_agent import KnowledgeAgent

    return KnowledgeAgent()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    knowledge_agent = create_knowledge_agent()
    try:
        configure_knowledge_agent(knowledge_agent)
        yield
    finally:
        knowledge_agent.retriever.store.close()


app = FastAPI(
    title="Agentic AI Workflow API",
    lifespan=lifespan,
)


@app.post("/workflow/run")
def run_workflow(state: dict[str, Any]) -> dict[str, Any]:
    question = state.get("question")
    if not isinstance(question, str) or not question.strip():
        raise HTTPException(
            status_code=422,
            detail="A non-empty question is required.",
        )

    return teacher_graph.invoke(state)
