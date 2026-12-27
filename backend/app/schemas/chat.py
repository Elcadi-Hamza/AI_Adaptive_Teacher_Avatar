from typing import Literal
from pydantic import BaseModel, Field

from app.schemas.quiz import QuizOut


class BoardAction(BaseModel):
    type: str                      # "write" | "highlight" | "clear"
    latex: str | None = None


class AvatarStep(BaseModel):
    """One step of the AvatarAction contract (P2 + P4)."""

    id: int
    speech: str
    emotion: str = "neutral"       # neutral | friendly | happy | concerned | encouraging
    gesture: str = "idle"          # idle | point_board | explain | nod
    board_action: BoardAction | None = None


class ChatRequest(BaseModel):
    classroom_action: Literal["generate_exercise"] | None = None
    student_id: str = Field(min_length=1, max_length=64)
    session_id: int | str | None = None

    message: str = Field(default="", max_length=2000)
    # plain text or LaTeX (e.g. already recognised by OCR)
    equation: str | None = Field(default=None, max_length=200)

    # the student's answer to `equation` / to quiz question `question_id`
    student_answer: str | None = Field(default=None, max_length=200)
    question_id: int | None = None


class ChatResponse(BaseModel):
    # --- AvatarAction contract (what P4 plays)
    student_id: str
    session_id: str | None
    intent: str
    steps: list[AvatarStep]
    next_action: str | None = None

    # --- context (optional for the frontend)
    source: str                    # "p2" | "local"
    warnings: list[str] = []
    perception: dict | None = None  # transcript / recognised LaTeX
    math: dict | None = None        # verified solution
    evaluation: dict | None = None  # answer correction
    progress: dict | None = None    # saved progress record
    exercise: QuizOut | None = None
    sources: list[dict] | None = None   # RAG sources cited by P2's teacher