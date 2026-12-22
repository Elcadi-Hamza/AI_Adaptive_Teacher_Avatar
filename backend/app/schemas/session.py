from datetime import datetime

from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    # P2 style id ("student-123") or the numeric database id
    student_id: str = Field(min_length=1, max_length=64)


class SessionOut(BaseModel):
    session_id: int
    student_id: str
    status: str                    # "active" | "ended"
    started_at: datetime
    ended_at: datetime | None = None