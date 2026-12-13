
from sqlalchemy import (
    Column, Integer, String, DateTime,
    ForeignKey, func, text
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class LearningSession(Base):

    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    started_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    ended_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    status = Column(
        String(20),
        default="active",
        server_default=text("'active'"),
        nullable=False
    )

    # Relationships
    student = relationship(
        "Student",
        back_populates="sessions"
    )

    quizzes = relationship(
        "Quiz",
        back_populates="session",
        cascade="all, delete-orphan"
    )
