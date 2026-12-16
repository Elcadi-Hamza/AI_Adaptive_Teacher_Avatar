from typing import Literal

from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    document: str
    page: int
    excerpt: str


class TeachingStep(BaseModel):
    title: str
    explanation: str
    latex: str | None = None


class TeacherResponse(BaseModel):
    language: str = "fr"
    explanation: str
    steps: list[TeachingStep]
    sources: list[SourceReference]
    key_takeaway: str
    next_action: Literal[
        "ask_question",
        "generate_exercise",
        "finish"
    ]


class ExerciseRequest(BaseModel):
    concept: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    original_equation: str | None = None


class GeneratedExercise(BaseModel):
    statement: str
    equation_latex: str
    concept: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    hint: str
    expected_skill: str


class SupervisorDecision(BaseModel):

    intent: Literal[
        "explain",
        "search_knowledge",
        "generate_exercise",
        "clarify",
        "evaluate_answer"
    ]

    reasoning: str

    required_agents: list[str]

    requires_math_verification: bool