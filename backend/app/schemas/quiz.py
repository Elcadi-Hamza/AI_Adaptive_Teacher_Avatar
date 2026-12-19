from pydantic import BaseModel, Field

from app.schemas.progress import Difficulty


class QuizGenerateRequest(BaseModel):
    # P2 style id ("student-123") or the numeric database id
    student_id: str = Field(min_length=1, max_length=64)
    session_id: int | str | None = None
    topic: str = Field(default="equations du premier degré", max_length=100)

    # If omitted: the student's latest next_difficulty, else "beginner"
    difficulty: Difficulty | None = None
    num_questions: int = Field(default=3, ge=1, le=10)

    # Only for tests / reproducible demos
    seed: int | None = None


class QuizQuestionOut(BaseModel):
    question_id: int
    position: int
    equation: str
    equation_latex: str
    skill: str


class QuizOut(BaseModel):
    quiz_id: int
    student_id: str | None
    session_id: str | None
    topic: str
    difficulty: str
    questions: list[QuizQuestionOut]


class AnswerIn(BaseModel):
    question_id: int
    answer: str = Field(default="", max_length=200)


class QuizSubmitRequest(BaseModel):
    quiz_id: int
    answers: list[AnswerIn] = Field(max_length=20)

    # Also write one Progress row per question (mastery computed by P3).
    # Leave False when P2's workflow already posts progress_record.
    record_progress: bool = False


class QuestionResult(BaseModel):
    question_id: int
    equation: str
    equation_latex: str
    skill: str
    student_answer: str
    correct: bool
    score: float | None
    error_type: str | None
    feedback: str
    expected_solutions: list[str]
    attempt_number: int


class QuizSubmitResponse(BaseModel):
    quiz_id: int
    total_questions: int
    answered: int
    correct_count: int
    score: float | None           # average of evaluable questions
    next_difficulty: str
    progress_recorded: int
    results: list[QuestionResult]