
from typing import Any, TypedDict


class TeacherState(TypedDict, total=False):
    question: str
    intent: str
    classroom_action: str
    history: list[dict[str, str]]
    last_score: float
    lesson: dict[str, Any]
    verified_steps: list[dict[str, Any]]
    steps: list[dict[str, Any]]
    next_action: str

    student_id: str
    session_id: int | str
    student_level: str

    equation: str
    student_answer: str
    concept: str
    skill: str
    difficulty: str
    verified_solution: str

    supervisor_decision: dict[str, Any]
    retrieved_documents: list[dict[str, Any]]
    knowledge_status: str
    knowledge_message: str

    explanation: dict[str, Any]
    exercise: dict[str, Any]
    assessment: dict[str, Any]
    assessment_feedback: str
    mastery: dict[str, Any]
    adaptive_decision: dict[str, Any]
    progress_record: dict[str, Any]
    skill_history: list[float]
    mastery_level: str
    current_difficulty: str

    error: str
    error_code: str
    error_details: dict[str, Any]
