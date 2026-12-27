from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.progress import Progress
from app.models.quiz import Quiz, QuizAttempt, QuizQuestion
from app.models.student import Student
from app.schemas.quiz import (
    QuestionResult, QuizGenerateRequest, QuizOut, QuizQuestionOut,
    QuizSubmitRequest, QuizSubmitResponse,
)
from app.services import math_service
from app.services.math_service import MathError
from app.services.progress_service import fallback_next_difficulty
from app.services.quiz_service import (
    QuizError, generate_questions, mastery_from_scores,
)
from app.services.student_lookup import (
    AUTO_CREATE_STUDENTS, create_placeholder_student, resolve_student,
)

router = APIRouter(
    prefix="/quiz",
    tags=["Quiz"]
)


def _public_id(student: Student | None) -> str | None:
    if student is None:
        return None
    return student.external_id or str(student.id)


def _quiz_out(quiz: Quiz) -> QuizOut:
    return QuizOut(
        quiz_id=quiz.id,
        student_id=_public_id(quiz.student),
        session_id=quiz.session_ref,
        topic=quiz.topic,
        difficulty=quiz.difficulty,
        questions=[
            QuizQuestionOut(
                question_id=q.id,
                position=q.position,
                equation=q.equation,
                equation_latex=q.equation_latex,
                skill=q.skill,
            )
            for q in quiz.questions
        ],
    )


def _suggested_difficulty(db: Session, student_id: int) -> str:
    row = (
        db.query(Progress.next_difficulty)
        .filter(
            Progress.student_id == student_id,
            Progress.next_difficulty.isnot(None),
        )
        .order_by(Progress.created_at.desc(), Progress.id.desc())
        .first()
    )
    return row[0] if row else "beginner"


# Used by P2 / the frontend to get a new set of exercises
@router.post(
    "/generate",
    response_model=QuizOut,
    status_code=status.HTTP_201_CREATED
)
def generate_quiz(
    data: QuizGenerateRequest,
    db: Session = Depends(get_db)
):
    student = resolve_student(db, data.student_id)
    if student is None and AUTO_CREATE_STUDENTS:
        student = create_placeholder_student(db, data.student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    difficulty = data.difficulty or _suggested_difficulty(db, student.id)

    recent = (
        db.query(QuizQuestion.equation)
        .join(Quiz, Quiz.id == QuizQuestion.quiz_id)
        .filter(Quiz.student_id == student.id)
        .order_by(QuizQuestion.id.desc())
        .limit(20)
        .all()
    )

    try:
        items = generate_questions(
            data.topic,
            difficulty,
            data.num_questions,
            avoid={r[0] for r in recent},
            seed=data.seed,
        )
    except QuizError as e:
        raise HTTPException(
            status_code=422,
            detail={"error_type": e.error_type, "message": e.message}
        )

    quiz = Quiz(
        student_id=student.id,
        session_ref=None if data.session_id is None else str(data.session_id),
        topic=data.topic,
        difficulty=difficulty,
    )
    db.add(quiz)
    db.flush()

    db.add_all([
        QuizQuestion(
            quiz_id=quiz.id,
            position=i,
            equation=item["equation"],
            equation_latex=item["equation_latex"],
            skill=item["skill"],
        )
        for i, item in enumerate(items, start=1)
    ])
    db.commit()
    db.refresh(quiz)

    return _quiz_out(quiz)


@router.get("/{quiz_id}", response_model=QuizOut)
def get_quiz(quiz_id: int, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return _quiz_out(quiz)


def _record_progress(
    db: Session, quiz: Quiz, question: QuizQuestion,
    score: float | None, error_type: str | None
) -> None:
    same_skill = (
        Progress.student_id == quiz.student_id,
        Progress.skill == question.skill,
    )
    previous = (
        db.query(Progress)
        .filter(*same_skill)
        .order_by(Progress.created_at.desc(), Progress.id.desc())
        .limit(4)
        .all()
    )
    mastery = mastery_from_scores([p.score for p in reversed(previous)] + [score])
    attempts = db.query(func.count(Progress.id)).filter(*same_skill).scalar() + 1

    db.add(Progress(
        student_id=quiz.student_id,
        session_ref=quiz.session_ref,
        skill=question.skill,
        topic=quiz.topic,
        score=score,
        mastery_level=mastery,
        difficulty=quiz.difficulty,
        error_type=error_type,
        attempts=attempts,
        next_difficulty=fallback_next_difficulty(quiz.difficulty, mastery, score),
    ))


# Used by the frontend: correct the answers, store the attempts
@router.post("/submit", response_model=QuizSubmitResponse)
def submit_quiz(
    data: QuizSubmitRequest,
    db: Session = Depends(get_db)
):
    quiz = db.get(Quiz, data.quiz_id)
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz not found.")

    questions = {q.id: q for q in quiz.questions}
    answers: dict[int, str] = {}
    for a in data.answers:
        if a.question_id not in questions:
            raise HTTPException(
                status_code=422,
                detail={
                    "error_type": "unknown_question",
                    "message": f"Question {a.question_id} is not part of this quiz.",
                }
            )
        answers[a.question_id] = a.answer

    results: list[QuestionResult] = []
    progress_recorded = 0

    for q in quiz.questions:
        answer = answers.get(q.id, "")
        try:
            checked = math_service.check_answer(q.equation, answer)
        except MathError as e:
            checked = {
                "correct": False, "score": None, "error_type": e.error_type,
                "feedback": e.message, "expected_solutions": [],
            }

        attempt_filter = [QuizAttempt.question_id == q.id]
        if quiz.student_id is not None:
            attempt_filter.append(QuizAttempt.student_id == quiz.student_id)
        previous = db.query(func.count(QuizAttempt.id)).filter(*attempt_filter).scalar()

        db.add(QuizAttempt(
            question_id=q.id,
            student_id=quiz.student_id,
            attempt_number=previous + 1,
            student_answer=answer,
            correct=checked["correct"],
            score=checked["score"],
            error_type=checked["error_type"],
        ))

        if data.record_progress and quiz.student_id is not None:
            _record_progress(db, quiz, q, checked["score"], checked["error_type"])
            progress_recorded += 1
            db.flush()

        results.append(QuestionResult(
            question_id=q.id,
            equation=q.equation,
            equation_latex=q.equation_latex,
            skill=q.skill,
            student_answer=answer,
            correct=checked["correct"],
            score=checked["score"],
            error_type=checked["error_type"],
            feedback=checked["feedback"],
            expected_solutions=checked["expected_solutions"],
            attempt_number=previous + 1,
        ))

    db.commit()

    scores = [r.score for r in results]
    valid = [s for s in scores if s is not None]
    average = round(sum(valid) / len(valid), 1) if valid else None

    return QuizSubmitResponse(
        quiz_id=quiz.id,
        total_questions=len(results),
        answered=sum(1 for r in results if r.student_answer.strip()),
        correct_count=sum(1 for r in results if r.correct),
        score=average,
        next_difficulty=fallback_next_difficulty(
            quiz.difficulty, mastery_from_scores(scores), average
        ),
        progress_recorded=progress_recorded,
        results=results,
    )


def _options(question):
    """Stable choices for a single rational root. Other problems use written answers."""
    from fractions import Fraction
    import random

    try:
        roots = math_service.solve_equation(question.equation)["solutions"]
        if len(roots) != 1:
            return []
        root = Fraction(roots[0])
    except (MathError, ValueError, ZeroDivisionError):
        return []
    rng = random.Random(question.id)
    choices = [root, *[root + d for d in rng.sample([-5, -3, -2, -1, 1, 2, 3, 5], 3)]]
    rng.shuffle(choices)
    return [str(v) for v in choices]


@router.get("/library/{student_ref}")
def quiz_library(student_ref: str, db: Session = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    student = resolve_student(db, student_ref)
    if not student:
        raise HTTPException(404, "Élève introuvable.")
    quizzes = db.query(Quiz).filter(Quiz.student_id == student.id).options(
        selectinload(Quiz.questions).selectinload(QuizQuestion.attempts)
    ).order_by(Quiz.id.desc()).all()
    items = []
    for quiz in quizzes:
        item = _quiz_out(quiz).model_dump()
        marks = []
        for dto, q in zip(item["questions"], quiz.questions):
            last = max((a for a in q.attempts if a.student_id == student.id),
                       key=lambda a: a.id, default=None)
            dto.update(options=_options(q), last_answer=last.student_answer if last else None,
                       last_score=last.score if last else None)
            if last and last.score is not None:
                marks.append(last.score)
        item.update(answered=len(marks), mark=round(sum(marks)/len(marks),1)
                    if marks and len(marks)==len(quiz.questions) else None)
        items.append(item)
    return items


def recommended_level(db, student_id):
    row = (db.query(Progress).filter(Progress.student_id == student_id,
           Progress.score.isnot(None)).order_by(Progress.created_at.desc(), Progress.id.desc()).first())
    code = (row.next_difficulty or row.difficulty) if row else "beginner"
    labels = {"beginner": "1 · Débutant", "intermediate": "2 · Intermédiaire", "advanced": "3 · Avancé"}
    if code not in labels:
        code = "beginner"
    reason = (f"Ton dernier score enregistré est de {row.score:g} sur 100."
              if row else "On commence par un diagnostic pour situer ton niveau.")
    return {"code": code, "label": labels[code], "reason": reason}


@router.get("/level/{student_ref}")
def student_level(student_ref: str, db: Session = Depends(get_db)):
    student = resolve_student(db, student_ref)
    if not student:
        raise HTTPException(404, "Élève introuvable.")
    return recommended_level(db, student.id)
