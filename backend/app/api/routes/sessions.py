from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.session import LearningSession
from app.schemas.session import SessionCreate, SessionOut
from app.services.student_lookup import (
    AUTO_CREATE_STUDENTS, create_placeholder_student, resolve_student,
)

router = APIRouter(
    prefix="/sessions",
    tags=["Sessions"]
)


def _out(s: LearningSession) -> SessionOut:
    return SessionOut(
        session_id=s.id,
        student_id=s.student.external_id or str(s.student.id),
        status=s.status,
        started_at=s.started_at,
        ended_at=s.ended_at,
    )


def _get_or_404(db: Session, session_id: int) -> LearningSession:
    session = db.get(LearningSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


# Start a learning session (the id is then used by chat, quiz and progress)
@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def start_session(data: SessionCreate, db: Session = Depends(get_db)):
    student = resolve_student(db, data.student_id)
    if student is None and AUTO_CREATE_STUDENTS:
        student = create_placeholder_student(db, data.student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    session = LearningSession(student_id=student.id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return _out(session)


# List sessions of a student (newest first)
@router.get("", response_model=list[SessionOut])
def list_sessions(
    student_id: str,
    limit: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db)
):
    student = resolve_student(db, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    rows = (
        db.query(LearningSession)
        .filter(LearningSession.student_id == student.id)
        .order_by(LearningSession.started_at.desc(), LearningSession.id.desc())
        .limit(limit)
        .all()
    )
    return [_out(s) for s in rows]


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)):
    return _out(_get_or_404(db, session_id))


# End a session (idempotent)
@router.post("/{session_id}/end", response_model=SessionOut)
def end_session(session_id: int, db: Session = Depends(get_db)):
    session = _get_or_404(db, session_id)
    if session.status != "ended":
        session.status = "ended"
        session.ended_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(session)
    return _out(session)