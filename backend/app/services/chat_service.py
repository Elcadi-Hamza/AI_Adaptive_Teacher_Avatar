"""Central chat pipeline (P3).

    perception (P1)  ->  prepare (DB + SymPy)  ->  P2 workflow (or local teacher)
                     ->  finalize (progress + history)  ->  ChatResponse

DB / SymPy work runs in a thread pool so the event loop is never blocked.
"""
import re
from dataclasses import dataclass, field

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.routes.progress import get_skill_summary, record_progress
from app.api.routes.quizzes import _quiz_out, generate_quiz, recommended_level
from app.class_scope import allowed, REFUSAL, plain
from app.models.chat import ChatMessage
from app.models.progress import Progress
from app.models.quiz import Quiz, QuizQuestion, QuizAttempt
from app.schemas.chat import AvatarStep, ChatResponse
from app.schemas.progress import ProgressCreate
from app.schemas.quiz import QuizGenerateRequest
from app.services import lesson_memory
from app.services import behavior, local_teacher, math_service, p1_client, p2_client
from app.services.math_service import MathError
from app.services.quiz_service import mastery_from_scores
from app.services.student_lookup import (
    AUTO_CREATE_STUDENTS, create_placeholder_student, resolve_student,
)

# (content, filename, content_type)
Upload = tuple[bytes, str | None, str | None]


@dataclass
class ChatInput:
    student_id: str
    session_id: int | str | None = None
    message: str = ""
    equation: str | None = None
    student_answer: str | None = None
    question_id: int | None = None
    image: Upload | None = None
    audio: Upload | None = None
    classroom_action: str | None = None


@dataclass
class Context:
    student: object
    student_ref: str
    session_id: int | str | None
    session_ref: str | None
    intent: str
    equation: str | None
    verified: dict | None
    assessment: dict | None
    question: dict | None
    student_context: dict
    skill: str | None
    topic: str
    difficulty: str
    agent_input: dict
    p2_payload: dict
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------- equation in text
_MATH_TOKEN = re.compile(r"[0-9A-Za-z+\-*/^().={}\\,_]+")
_GREETING = re.compile(
    r"^(?:(?:bonjour|bonsoir|salut|coucou|hello|hi)"
    r"(?:[, ]+(?:professeur|madame|monsieur|madame la prof|prof))?"
    r"(?:[.!?,\s]+(?:[cç]a va|comment (?:vas[- ]tu|allez[- ]vous|[cç]a va)))?"
    r"|[cç]a va(?: bien)?(?: et (?:toi|vous))?|comment (?:vas[- ]tu|allez[- ]vous|[cç]a va)"
    r"|merci(?: beaucoup)?|au revoir|à bientôt|bonne journée|et toi|et vous)"
    r"(?:[, ]+(?:professeur|madame|monsieur))?[.!?,\s]*$",
    re.IGNORECASE,
)


def _is_greeting(message: str) -> bool:
    return bool(_GREETING.fullmatch(message.strip()))


def _is_math_token(t: str) -> bool:
    return bool(_MATH_TOKEN.fullmatch(t)) and (len(t) == 1 or any(c in t for c in "0123456789=+-*/^()\\"))


def extract_equation(message: str) -> str | None:
    """'Résous 2x + 6 = 14 stp' -> '2x+6=14'"""
    tokens = [t.rstrip(".,;:?!") for t in message.split()]
    tokens = [t for t in tokens if t]
    for i, t in enumerate(tokens):
        if "=" in t and _is_math_token(t):
            lo = i
            while lo > 0 and _is_math_token(tokens[lo - 1]):
                lo -= 1
            hi = i
            while hi < len(tokens) - 1 and _is_math_token(tokens[hi + 1]):
                hi += 1
            candidate = "".join(tokens[lo:hi + 1])
            if candidate.count("=") == 1 and not candidate.startswith("=") and not candidate.endswith("="):
                return candidate
    return None


# -------------------------------------------------------------- perception
async def _perceive(inp: ChatInput):
    message = inp.message.strip()
    equation = (inp.equation or "").strip()
    perception: dict = {}

    if inp.audio:
        data = await p1_client.speech_to_text(*inp.audio)
        perception["transcript"] = data["text"]
        perception["stt"] = {k: data.get(k) for k in ("language", "audio_duration_s", "inference_time_s")}
        if not message:
            message = data["text"].strip()

    if inp.image:
        data = await p1_client.ocr_image(*inp.image)
        perception["recognized_latex"] = data["latex"]
        perception["ocr_time_s"] = data.get("inference_time_s")
        if not equation:
            equation = data["latex"].strip()

    return message, equation, (perception or None)


# ----------------------------------------------------------------- prepare
def sheet_size(message):
    words = "zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf vingt".split()
    quantities = r"-?\d+|une|" + "|".join(words)
    match = re.search(r"(?<!\w)(" + quantities + r")\s+(?:petits? |nouveaux? )?(?:exer?cices?|exos?|questions?|equations?|problemes?|qcm)\b", plain(message))
    if not match:
        return 3 if re.search(r"\b(?:plusieurs|des|quelques) (?:exer?cices|exos|questions|equations)\b", plain(message)) else 1
    value = match[1]
    if len(value) > 10:
        raise HTTPException(422, "Choisis entre 1 et 10 exercices par épreuve.")
    n = words.index(value) if value in words else 1 if value == "une" else int(value)
    if not 1 <= n <= 10:
        raise HTTPException(422, "Choisis entre 1 et 10 exercices par épreuve.")
    return n


def _prepare(db: Session, inp: ChatInput, message: str, equation: str) -> Context:
    student = resolve_student(db, inp.student_id)
    if student is None and AUTO_CREATE_STUDENTS:
        student = create_placeholder_student(db, inp.student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    student_ref = student.external_id or str(student.id)
    session_ref = None if inp.session_id is None else str(inp.session_id)
    warnings: list[str] = []

    # quiz question context
    question = None
    if inp.question_id is not None:
        q = db.get(QuizQuestion, inp.question_id)
        if q is None or q.quiz.student_id not in (None, student.id):
            raise HTTPException(status_code=404, detail="Question not found.")
        question = {
            "question_id": q.id, "skill": q.skill, "topic": q.quiz.topic,
            "difficulty": q.quiz.difficulty, "equation": q.equation,
        }
        equation = q.equation  # grade only the assigned equation

    if not equation:
        equation = extract_equation(message) or ""

    # conversation memory (before the new message is stored)
    hist_q = db.query(ChatMessage).filter(ChatMessage.student_id == student.id)
    hist_q = hist_q.filter(ChatMessage.session_ref == session_ref)
    rows = hist_q.order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(6).all()
    history = [{"role": r.role, "content": r.content.split(lesson_memory.MARKER, 1)[0]} for r in reversed(rows)]

    request = None
    lesson = {}
    if not question and not inp.classroom_action and inp.student_answer is None:
        request = lesson_memory.followup(message)
        if request:
            lesson = lesson_memory.recall(db, student.id, session_ref, history)
            if equation and equation != lesson.get("equation"):
                lesson = {}
            equation = equation or lesson.get("equation", "")

    # intent hint (P2's supervisor can overrule it)
    if not allowed(message, bool(equation or question or request or _is_greeting(message))):
        intent = "out_of_scope"
        equation = ""
        request = None
    elif not question and inp.student_answer is None and re.search(
        r"\b(?:exer?cices?|exos?|epreuve|qcm|quiz)\b|(?:genere|donne|prepare|cree).*?(?:equations|questions|problemes)", plain(message)
    ) and (not equation or re.search("genere|donne|prepare|cree", plain(message))):
        intent = "generate_exercise"
    elif request == "similar":
        intent = "generate_exercise"
    elif request == "clarify":
        intent = "clarify"
    elif inp.classroom_action == "generate_exercise" and not equation:
        intent = "generate_exercise"
    elif not equation and _is_greeting(message):
        intent = "greeting"
    elif inp.student_answer is not None and equation:
        intent = "check_answer"
    elif equation:
        intent = "explain_equation"
    elif re.search(r"exercice|quiz|entra[iî]n|similaire|encore un", message, re.I):
        intent = "generate_exercise"
    else:
        intent = "chat"
        if inp.student_answer is not None:
            warnings.append("answer_without_equation")

    # verified mathematics (SymPy)
    verified = assessment = math_error = None
    if equation:
        try:
            verified = math_service.solve_equation(equation)
            if intent == "check_answer":
                assessment = math_service.check_answer(equation, inp.student_answer)
        except MathError as e:
            math_error = {"error_type": e.error_type, "message": e.message}
            intent = "invalid_equation"

    # student context
    last = (
        db.query(Progress)
        .filter(Progress.student_id == student.id)
        .order_by(Progress.created_at.desc(), Progress.id.desc())
        .first()
    )
    skills = get_skill_summary(student_ref=student_ref, db=db)
    student_context = {
        "student_level": last.mastery_level if last else "unknown",
        "difficulty": (last.next_difficulty if last and last.next_difficulty else "beginner"),
        "skills": [s.model_dump(mode="json") for s in skills],
    }

    # skill / topic / difficulty of what is being worked on (P2 needs them)
    kind = verified["equation_type"] if verified else None
    skill = question["skill"] if question else (f"{kind}_equation" if kind else None)
    topic = question["topic"] if question else (
        "equations du second degré" if kind == "quadratic" else "equations du premier degré")
    difficulty = question["difficulty"] if question else student_context["difficulty"]

    if intent == "generate_exercise":
        student_context["level"] = recommended_level(db, student.id)
        difficulty = student_context["level"]["code"]
        student_context["difficulty"] = difficulty
        student_context["size"] = sheet_size(message)
        if re.search(r"second|quadrati|2e|2eme|deuxieme", plain(message)):
            topic = "equations du second degré"

    skill_scores = []
    skill_level = None
    if skill:
        rows_s = (
            db.query(Progress.score)
            .filter(Progress.student_id == student.id, Progress.skill == skill,
                    Progress.score.isnot(None))
            .order_by(Progress.created_at.desc(), Progress.id.desc())
            .limit(10).all()
        )
        skill_scores = [r[0] for r in reversed(rows_s)]
        skill_level = next((x.mastery_level for x in skills if x.skill == skill), None)

    parts = [message] if message else []
    if equation and equation not in message:
        parts.append(f"[équation: {equation}]")
    if inp.student_answer is not None:
        parts.append(f"[réponse: {inp.student_answer}]")
    db.add(ChatMessage(
        student_id=student.id, session_ref=session_ref, role="user",
        content=(" ".join(parts) or "(vide)")[:4000],
    ))
    db.flush()

    agent_input = {                       # names follow AgentState (architecture doc)
        "student_id": student_ref,
        "session_id": inp.session_id,
        "user_question": message,
        "equation_latex": equation or None,
        "student_answer": inp.student_answer,
        "intent_hint": intent,
        "student_level": student_context["student_level"],
        "student_context": student_context,
        "history": history,
        "question": question,
        "verified_solution": verified,
        "assessment": assessment,
        "math_error": math_error,
        "exercise": None,
    }

    # Input of P2's LangGraph workflow (TeacherState keys, None values dropped)
    if intent == "check_answer":
        question_text = f"{message} Voici ma réponse à l'équation {equation} : {inp.student_answer}".strip()
    elif message:
        question_text = message
    elif intent == "explain_equation":
        question_text = f"Explique-moi comment résoudre l'équation {equation}"
    elif intent == "generate_exercise":
        question_text = "Donne-moi un exercice"
    else:
        question_text = message
    level = skill_level or student_context["student_level"]
    p2_payload = {
        "student_id": student_ref,
        "session_id": inp.session_id,
        "question": question_text,
        "equation": equation or None,
        "student_answer": inp.student_answer,
        "skill": skill,
        "concept": topic,
        "difficulty": difficulty,
        "current_difficulty": difficulty,
        "skill_history": skill_scores,
        "student_level": "beginner" if level in (None, "unknown") else level,
        "verified_solution": (
            ", ".join(verified["solutions"])
            if verified and verified["solution_type"] == "finite" else None),
    }
    if request or intent in {"chat", "greeting"}:
        p2_payload["history"] = history
        if last is not None:
            p2_payload["last_score"] = last.score
    if request and not math_error:
        p2_payload["classroom_action"] = intent
        p2_payload["lesson"] = lesson
        p2_payload["verified_steps"] = verified["steps"] if verified else []
    elif intent == "greeting":
        p2_payload["classroom_action"] = "conversation"
    elif question and intent == "check_answer":
        p2_payload["classroom_action"] = "evaluate_answer"
    elif intent == "generate_exercise":
        p2_payload["classroom_action"] = "generate_exercise"
    p2_payload = {k: v for k, v in p2_payload.items() if v is not None}

    return Context(
        student=student, student_ref=student_ref, session_id=inp.session_id,
        session_ref=session_ref, intent=intent, equation=equation or None,
        verified=verified, assessment=assessment, question=question,
        student_context=student_context, skill=skill, topic=topic,
        difficulty=difficulty, agent_input=agent_input,
        p2_payload=p2_payload, warnings=warnings,
    )


# ---------------------------------------------------------------- finalize
def _normalize_steps(result: dict | None) -> list[AvatarStep] | None:
    if not result:
        return None
    items = result.get("steps") or result.get("avatar_actions")
    if not isinstance(items, list) or not items:
        return None
    steps = []
    try:
        for i, it in enumerate(items, start=1):
            if isinstance(it, str):
                it = {"speech": it}
            steps.append(AvatarStep.model_validate({**it, "id": it.get("id", i)}))
    except (ValidationError, AttributeError, TypeError):
        return None
    return steps


def _fallback_progress(db: Session, ctx: Context):
    """P3-side progress record, used when P2 did not send `progress_record`."""
    a = ctx.assessment
    skill = ctx.skill or "unknown"

    same = (Progress.student_id == ctx.student.id, Progress.skill == skill)
    previous = (
        db.query(Progress).filter(*same)
        .order_by(Progress.created_at.desc(), Progress.id.desc()).limit(4).all()
    )
    mastery = mastery_from_scores([p.score for p in reversed(previous)] + [a["score"]])
    count = db.query(func.count(Progress.id)).filter(*same).scalar()

    return record_progress(
        student_ref=ctx.student_ref,
        data=ProgressCreate(
            session_id=ctx.session_id, skill=skill, topic=ctx.topic, score=a["score"],
            mastery_level=mastery, difficulty=ctx.difficulty,
            error_type=a["error_type"], attempts=count + 1,
        ),
        db=db,
    )


def _validated_sources(p2_raw: dict | None) -> list[dict] | None:
    if not isinstance(p2_raw, dict):
        return None

    explanation = p2_raw.get("explanation")
    retrieved_documents = p2_raw.get("retrieved_documents")
    if not isinstance(explanation, dict) or not isinstance(retrieved_documents, list):
        return None

    available: dict[tuple[str, int], str] = {}
    for document in retrieved_documents:
        if not isinstance(document, dict):
            continue
        name = document.get("source")
        page = document.get("page")
        text = document.get("text")
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(page, int)
            or isinstance(page, bool)
            or not isinstance(text, str)
            or not text.strip()
        ):
            continue
        available.setdefault((name.strip(), page), text)

    citations = explanation.get("sources")
    if not isinstance(citations, list):
        return None

    sources = []
    seen = set()
    for citation in citations:
        if not isinstance(citation, dict):
            continue
        name = citation.get("document")
        page = citation.get("page")
        if not isinstance(name, str) or not isinstance(page, int) or isinstance(page, bool):
            continue

        key = (name.strip(), page)
        text = available.get(key)
        if not key[0] or text is None or key in seen:
            continue

        excerpt = re.sub(r"\s+", " ", text).strip()
        if len(excerpt) > 240:
            excerpt = excerpt[:240].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
        sources.append({"document": key[0], "page": page, "excerpt": excerpt})
        seen.add(key)

    return sources or None


def _store_p2_exercise(db: Session, ctx: Context, ex: dict):
    """Keep an exercise generated by P2 as a quiz, so it can be answered by question_id."""
    equation = str(ex.get("equation_latex") or "").strip()[:200]
    try:
        solved = math_service.solve_equation(equation)
    except MathError:
        return None
    if solved["solution_type"] != "finite":
        return None

    difficulty = ex.get("difficulty")
    if difficulty not in ("beginner", "intermediate", "advanced"):
        difficulty = ctx.difficulty
    if difficulty != ctx.difficulty or ("second" in ctx.topic and solved["equation_type"] != "quadratic"):
        return None
    quiz = Quiz(
        student_id=ctx.student.id, session_ref=ctx.session_ref,
        topic=str(ex.get("concept") or ctx.topic)[:100], difficulty=difficulty,
    )
    db.add(quiz)
    db.flush()
    db.add(QuizQuestion(
        quiz_id=quiz.id, position=1, equation=equation,
        equation_latex=solved["equation_latex"][:400],
        skill=str(ex.get("expected_skill") or f"{solved['equation_type']}_equation")[:100],
    ))
    db.flush()
    db.refresh(quiz)
    return _quiz_out(quiz)


def _finalize(db: Session, ctx: Context, p2_raw: dict | None, warnings: list[str]) -> ChatResponse:
    # exercise proposed by P2 -> stored as a quiz (answerable by question_id)
    exercise_out = None
    p2_exercise_bad = False
    raw_ex = (p2_raw or {}).get("exercise")
    if isinstance(raw_ex, dict) and raw_ex.get("equation_latex"):
        exercise_out = _store_p2_exercise(db, ctx, raw_ex)
        if exercise_out is None:
            p2_exercise_bad = True
            warnings.append("p2_exercise_rejected")

    avatar = None if p2_exercise_bad else behavior.adapt_p2_result(p2_raw, ctx.assessment)
    steps = _normalize_steps(avatar)
    source = "p2"

    if ctx.intent == "generate_exercise" and not exercise_out:
        steps = None
    if steps is None:                        # P3's local teacher answers
        if p2_raw is not None and not p2_exercise_bad:
            code = p2_raw.get("error_code")
            warnings.append(f"p2_error: {code}" if code else "p2_invalid_response")
        if (ctx.intent == "generate_exercise" or p2_exercise_bad) and exercise_out is None:
            exercise_out = generate_quiz(
                QuizGenerateRequest(student_id=ctx.student_ref, session_id=ctx.session_id, num_questions=ctx.student_context.get("size", 1), difficulty=ctx.difficulty, topic=ctx.topic),
                db=db,
            )
            ctx.agent_input["intent_hint"] = "generate_exercise"
        ctx.agent_input["exercise"] = exercise_out.model_dump(mode="json") if exercise_out else None
        avatar = local_teacher.build_response(ctx.agent_input)
        steps = [AvatarStep.model_validate(x) for x in avatar["steps"]]
        source = "local"

    intent = avatar.get("intent") or ctx.intent
    next_action = avatar.get("next_action")
    if ctx.intent == "out_of_scope":
        source, intent = "local", ctx.intent
        steps = [AvatarStep(id=1, speech=REFUSAL, gesture="nod", emotion="friendly")]
        next_action = None
    if exercise_out and ctx.intent == "generate_exercise":
        level = ctx.student_context["level"]
        n = len(exercise_out.questions)
        intro = f"Niveau {level['label'].replace(' · ', ', ')}. {level['reason']} "
        aims = {
            "beginner": ("isoler une inconnue", "utiliser la racine carrée"),
            "intermediate": ("regrouper les termes en x", "factoriser un trinôme"),
            "advanced": ("résoudre des équations avec fractions ou parenthèses", "utiliser le discriminant"),
        }
        if source == "local":
            goal = aims[level["code"]][int("second" in ctx.topic)]
            intro += f"On va travailler un objectif précis, {goal}. "
        intro += f"Ta feuille de {n} exercice{'s' if n > 1 else ''} est prête dans Exercices."
        steps = [AvatarStep(id=1, speech=intro, emotion="encouraging", gesture="nod")] + (
            [step.model_copy(update={"id": i}) for i, step in enumerate(steps, 2)] if n == 1 else [])
        intent = "generate_exercise"

    if ctx.question and ctx.assessment is not None:
        qid = ctx.question["question_id"]
        count = db.query(func.count(QuizAttempt.id)).filter(
            QuizAttempt.student_id == ctx.student.id, QuizAttempt.question_id == qid
        ).scalar()
        check = ctx.assessment
        db.add(QuizAttempt(question_id=qid, student_id=ctx.student.id,
            attempt_number=count + 1, student_answer=ctx.agent_input["student_answer"],
            correct=check["correct"], score=check["score"], error_type=check["error_type"]))
    # progress: P2's record wins, otherwise P3 records the evaluation itself
    saved = None
    pr = (p2_raw or {}).get("progress_record")
    if pr:
        try:
            pr = dict(pr)
            pr.pop("student_id", None)
            adaptive = (p2_raw or {}).get("adaptive_decision") or {}
            if not pr.get("next_difficulty") and adaptive.get("next_difficulty"):
                pr["next_difficulty"] = adaptive["next_difficulty"]
            pr.setdefault("session_id", ctx.session_id)
            saved = record_progress(student_ref=ctx.student_ref, data=ProgressCreate.model_validate(pr), db=db)
        except ValidationError:
            warnings.append("invalid_progress_record_from_p2")
    if saved is None and ctx.assessment is not None:
        saved = _fallback_progress(db, ctx)

    remembered = ctx.equation if ctx.verified else None
    if exercise_out and exercise_out.questions:
        remembered = exercise_out.questions[0].equation
    db.add(ChatMessage(
        student_id=ctx.student.id, session_ref=ctx.session_ref, role="assistant",
        content=lesson_memory.remember(" ".join(x.speech for x in steps), remembered, steps),
    ))
    db.commit()

    v = ctx.verified
    expl = (p2_raw or {}).get("explanation") if source == "p2" else None
    return ChatResponse(
        student_id=ctx.student_ref,
        session_id=ctx.session_ref,
        intent=intent,
        steps=steps,
        next_action=next_action,
        source=source,
        warnings=warnings,
        math=({k: v[k] for k in ("equation_latex", "variable", "equation_type", "solution_type",
                                 "solutions", "solutions_latex")} if v else None),
        evaluation=ctx.assessment,
        progress=saved.model_dump() if saved else None,
        exercise=exercise_out,
        sources=_validated_sources(p2_raw),
    )


# -------------------------------------------------------------------- main
async def handle_chat(db: Session, inp: ChatInput) -> ChatResponse:
    """Raises HTTPException (4xx) or p1_client.P1Error (perception failures)."""
    if not any([inp.message.strip(), (inp.equation or "").strip(), inp.student_answer is not None,
                inp.question_id is not None, inp.image, inp.audio]):
        raise HTTPException(
            status_code=422,
            detail={"error_type": "empty_request",
                    "message": "Send a message, an equation, an answer, an image or audio."},
        )

    message, equation, perception = await _perceive(inp)
    ctx = await run_in_threadpool(_prepare, db, inp, message, equation)
    warnings = list(ctx.warnings)

    await run_in_threadpool(db.commit)

    p2_result = None
    if ctx.intent not in {"invalid_equation", "out_of_scope"} and (ctx.intent != "generate_exercise" or ctx.student_context.get("size", 1) == 1):
        try:
            p2_result = await p2_client.run_workflow(ctx.p2_payload)
        except p2_client.P2Error as e:
            if not p2_client.fallback_enabled():
                raise HTTPException(
                    status_code=502,
                    detail={"error_type": "p2_failed", "message": str(e)},
                )
            warnings.append(f"p2_failed: {str(e)[:150]}")

    response = await run_in_threadpool(_finalize, db, ctx, p2_result, warnings)
    response.perception = perception
    return response
