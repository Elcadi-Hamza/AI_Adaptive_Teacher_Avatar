from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.progress import Progress
from app.schemas.progress import (
    ProgressCreate, ProgressCreated, ProgressRead, SkillSummary
)
from app.services.progress_service import fallback_next_difficulty
from app.services.student_lookup import (
    AUTO_CREATE_STUDENTS, create_placeholder_student, resolve_student
)

router = APIRouter(
    prefix="/students",
    tags=["Progress"]
)


# P2 -> P3: store one progress_record
@router.post(
    "/{student_ref}/progress",
    response_model=ProgressCreated,
    status_code=status.HTTP_201_CREATED
)
def record_progress(
    student_ref: str,
    data: ProgressCreate,
    db: Session = Depends(get_db)
):
    student = resolve_student(db, student_ref)

    if student is None and AUTO_CREATE_STUDENTS:
        student = create_placeholder_student(db, student_ref)

    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    next_difficulty = data.next_difficulty or fallback_next_difficulty(
        data.difficulty, data.mastery_level, data.score
    )

    record = Progress(
        student_id=student.id,
        session_ref=None if data.session_id is None else str(data.session_id),
        skill=data.skill,
        topic=data.topic,
        score=data.score,
        mastery_level=data.mastery_level,
        difficulty=data.difficulty,
        error_type=data.error_type,
        attempts=data.attempts,
        next_difficulty=next_difficulty,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return ProgressCreated(
        progress_id=record.id,
        student_id=student_ref,
        skill=record.skill,
        score=record.score,
        mastery_level=record.mastery_level,
        next_difficulty=next_difficulty,
    )


# Full history (newest first), optionally filtered by skill
@router.get("/{student_ref}/progress", response_model=list[ProgressRead])
def get_progress_history(
    student_ref: str,
    skill: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db)
):
    student = resolve_student(db, student_ref)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    query = db.query(Progress).filter(Progress.student_id == student.id)
    if skill:
        query = query.filter(Progress.skill == skill)

    return (
        query.order_by(Progress.created_at.desc(), Progress.id.desc())
        .limit(limit)
        .all()
    )


# Latest state per skill (what P2 needs before the next LangGraph call)
@router.get(
    "/{student_ref}/progress/skills",
    response_model=list[SkillSummary]
)
def get_skill_summary(
    student_ref: str,
    db: Session = Depends(get_db)
):
    student = resolve_student(db, student_ref)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    rows = (
        db.query(Progress)
        .filter(Progress.student_id == student.id)
        .order_by(Progress.created_at, Progress.id)
        .all()
    )

    latest: dict[str, Progress] = {}
    for row in rows:          # later rows overwrite earlier ones
        latest[row.skill] = row

    return [
        SkillSummary(
            skill=r.skill,
            topic=r.topic,
            last_score=r.score,
            mastery_level=r.mastery_level,
            difficulty=r.difficulty,
            next_difficulty=r.next_difficulty,
            attempts=r.attempts,
            updated_at=r.created_at,
        )
        for r in latest.values()
    ]