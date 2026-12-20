from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, func
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class Quiz(Base):

    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    # Optional link to a LearningSession row (kept from the first schema)
    session_id = Column(
        Integer,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    # Session id as sent by P2 (int or string), stored as text
    session_ref = Column(String(64), nullable=True)

    topic = Column(String(100), nullable=False)
    difficulty = Column(String(20), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationships
    session = relationship("LearningSession", back_populates="quizzes")
    student = relationship("Student")
    questions = relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.position"
    )


class QuizQuestion(Base):

    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)

    quiz_id = Column(
        Integer,
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    position = Column(Integer, nullable=False)
    equation = Column(String(200), nullable=False)
    equation_latex = Column(String(400), nullable=False)
    skill = Column(String(100), nullable=False)

    quiz = relationship("Quiz", back_populates="questions")
    attempts = relationship(
        "QuizAttempt",
        back_populates="question",
        cascade="all, delete-orphan"
    )


class QuizAttempt(Base):

    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)

    question_id = Column(
        Integer,
        ForeignKey("quiz_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    attempt_number = Column(Integer, nullable=False, default=1)
    student_answer = Column(String(200), nullable=False, default="")
    correct = Column(Boolean, nullable=False)

    # null = answer could not be evaluated (same rule as the P2 contract)
    score = Column(Float, nullable=True)
    error_type = Column(String(50), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    question = relationship("QuizQuestion", back_populates="attempts")