
from sqlalchemy import (
    Column, Integer, String, Float, ForeignKey
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class Progress(Base):

    __tablename__ = "progress"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    score = Column(Float, nullable=False)

    topic = Column(String(100), nullable=False)

    mastery_level = Column(String(30), nullable=False)

    # Relationship
    student = relationship(
        "Student",
        back_populates="progress_records"
    )
