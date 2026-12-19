from sqlalchemy import Column, Integer, String, DateTime, func
from sqlalchemy.orm import relationship

from app.database.base import Base


class Student(Base):

    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)

    # Identifier used by P2 / LangGraph (e.g. "student-123").
    # Our integer id stays the primary key; this is the external alias.
    external_id = Column(
        String(64),
        unique=True,
        nullable=True,
        index=True
    )

    username = Column(
        String(50),
        unique=True,
        nullable=False
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationships
    sessions = relationship(
        "LearningSession",
        back_populates="student",
        cascade="all, delete-orphan"
    )

    progress_records = relationship(
        "Progress",
        back_populates="student",
        cascade="all, delete-orphan"
    )