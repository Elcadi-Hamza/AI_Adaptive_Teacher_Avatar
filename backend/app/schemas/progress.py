from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Values defined in the P2 -> P3 contract
MasteryLevel = Literal[
    "unknown", "beginner", "developing",
    "intermediate", "advanced", "mastered"
]
Difficulty = Literal["beginner", "intermediate", "advanced"]


class ProgressCreate(BaseModel):
    """Body of POST /api/students/{student_id}/progress (P2 contract).

    Extra fields (e.g. `student_id` from the raw event) are ignored.
    """

    session_id: int | str | None = None
    skill: str = Field(min_length=1, max_length=100)
    topic: str | None = Field(default=None, max_length=100)
    score: float | None = Field(default=None, ge=0, le=100)
    mastery_level: MasteryLevel
    difficulty: Difficulty
    error_type: str | None = Field(default=None, max_length=50)
    attempts: int = Field(ge=0)

    # Not in the P2 payload today. Used if P2 sends it
    # (adaptive_decision.next_difficulty), otherwise we compute a fallback.
    next_difficulty: Difficulty | None = None


class ProgressCreated(BaseModel):
    success: bool = True
    progress_id: int
    student_id: str
    skill: str
    score: float | None
    mastery_level: str
    next_difficulty: str


class ProgressRead(BaseModel):
    id: int
    session_ref: str | None
    skill: str
    topic: str | None
    score: float | None
    mastery_level: str
    difficulty: str
    error_type: str | None
    attempts: int
    next_difficulty: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SkillSummary(BaseModel):
    """Latest state per skill - what P2 needs for the next LangGraph call."""

    skill: str
    topic: str | None
    last_score: float | None
    mastery_level: str
    difficulty: str
    next_difficulty: str | None
    attempts: int
    updated_at: datetime