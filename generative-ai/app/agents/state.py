
from typing import Any, TypedDict


class TeacherState(TypedDict, total=False):
    question: str
    intent: str

    student_id: str
    student_level: str

    equation: str
    verified_solution: str

    retrieved_documents: list[dict[str, Any]]

    explanation: dict[str, Any]
    exercise: dict[str, Any]

    error: str
