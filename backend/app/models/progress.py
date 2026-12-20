from sqlalchemy import (
    Column, Integer, String, Float, DateTime, ForeignKey, func
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class Progress(Base):
    """One row per `progress_record` event sent by P2 (history kept)."""

    __tablename__ = "progress"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # P2 may send an int or a string session id -> stored as text
    session_ref = Column(String(64), nullable=True)

    skill = Column(String(100), nullable=False, index=True)
    topic = Column(String(100), nullable=True)

    # null = the answer could not be evaluated
    score = Column(Float, nullable=True)

    mastery_level = Column(String(30), nullable=False)
    difficulty = Column(String(20), nullable=False)
    error_type = Column(String(50), nullable=True)
    attempts = Column(Integer, nullable=False, default=1)
    next_difficulty = Column(String(20), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationship
    student = relationship(
        "Student",
        back_populates="progress_records"
    )