from typing import Literal

from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    document: str
    page: int
    excerpt: str


class KnowledgeDocument(BaseModel):
    """Document contract exchanged between the RAG agent and LangGraph."""

    text: str
    source: str | None = None
    page: int | None = None
    score: float | None = None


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
        "conversation",
        "explain",
        "search_knowledge",
        "generate_exercise",
        "clarify",
        "evaluate_answer"
    ]

    reasoning: str

    required_agents: list[str]

    requires_math_verification: bool


class AssessmentRequest(BaseModel):
    """Input contract for deterministic mathematical assessment."""

    equation: str
    student_answer: str
    expected_skill: str
    concept: str | None = None


class MathVerification(BaseModel):
    """Result of parsing and solving the submitted equation."""

    equation: str
    normalized_equation: str | None = None
    solutions: list[str] = Field(default_factory=list)
    status: Literal["verified", "invalid", "unsupported"]
    error: str | None = None


class AssessmentResult(BaseModel):
    """Deterministic assessment result consumed by the graph later."""

    status: Literal[
        "correct",
        "incorrect",
        "ungradable",
        "invalid_equation"
    ]
    score: float | None = None
    student_answer: str
    correct_solution: list[str] = Field(default_factory=list)
    error_type: str | None = None
    feedback: str
    skill: str


class SkillHistory(BaseModel):
    """Scores available for one skill before the next adaptive decision."""

    skill: str
    scores: list[float] = Field(default_factory=list)
    current_difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner"


class AdaptiveDecision(BaseModel):
    """Mastery snapshot and next difficulty for one skill."""

    skill: str
    attempts: int
    average_score: float | None = None
    mastery_level: Literal[
        "unknown",
        "beginner",
        "developing",
        "intermediate",
        "advanced",
        "mastered",
    ]
    current_difficulty: Literal["beginner", "intermediate", "advanced"]
    next_difficulty: Literal["beginner", "intermediate", "advanced"]


class ProgressRecord(BaseModel):
    """P3-compatible progress event emitted by the Agentic workflow."""

    student_id: str | None = None
    session_id: int | str | None = None
    skill: str
    topic: str | None = None
    score: float | None = None
    mastery_level: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    error_type: str | None = None
    attempts: int
