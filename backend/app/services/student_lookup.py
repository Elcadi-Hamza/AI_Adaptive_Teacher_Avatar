from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.student import Student

# P2 fires events with ids like "student-123". If the student does not exist
# yet we create a placeholder instead of losing the progress record.
AUTO_CREATE_STUDENTS = True


def resolve_student(db: Session, student_ref: str) -> Student | None:
    """Find a student by external id ("student-123") or by numeric DB id."""
    student = db.query(Student).filter(
        Student.external_id == student_ref
    ).first()

    if student is None and student_ref.isdigit():
        student = db.query(Student).filter(
            Student.id == int(student_ref)
        ).first()

    return student


def create_placeholder_student(db: Session, student_ref: str) -> Student | None:
    student = Student(
        external_id=student_ref,
        username=student_ref[:50],
        email=f"{student_ref}@auto.local"[:255],
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Race condition or username/email clash: try to find it again
        return resolve_student(db, student_ref)
    db.refresh(student)
    return student