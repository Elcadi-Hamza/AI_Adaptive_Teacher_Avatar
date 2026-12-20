"""Behavior Controller: P2's teaching output -> AvatarAction steps.

P2's workflow returns the final LangGraph state:
    explanation: {explanation, steps[{title, explanation, latex}], key_takeaway, next_action, sources}
    exercise:    {statement, equation_latex, hint, difficulty, concept, expected_skill}
It does not decide gestures, emotions or board actions: this module does.
"""
import re

from app.services.local_teacher import speakable

# P2 next_action -> P3 / frontend next_action
_NEXT = {
    "ask_question": "wait_student_answer",
    "generate_exercise": "generate_exercise",
    "finish": "finish",
}

MAX_SPEECH_CHARS = 350        # keeps each TTS call short (P1 limit is 2000)


def _chunks(text: str, max_len: int = MAX_SPEECH_CHARS) -> list[str]:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return []
    out, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        while len(sentence) > max_len:               # very long sentence
            cut = sentence.rfind(" ", 0, max_len)
            cut = cut if cut > 0 else max_len
            if current:
                out.append(current)
                current = ""
            out.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if current and len(current) + 1 + len(sentence) > max_len:
            out.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        out.append(current)
    return out


def _s(speech: str, emotion: str, gesture: str, board: tuple | None = None) -> dict:
    step = {"speech": speakable(speech), "emotion": emotion, "gesture": gesture}
    if board and board[1]:
        step["board_action"] = {"type": board[0], "latex": board[1]}
    return step


def _reaction_steps(assessment: dict | None) -> list[dict]:
    """Immediate reaction to the student's answer (P3's SymPy correction)."""
    if not assessment:
        return []
    if assessment.get("correct"):
        return [_s("Bravo, c'est la bonne réponse !", "happy", "nod")]
    if assessment.get("score") is not None:
        return [_s(assessment.get("feedback") or "La réponse est incorrecte.", "concerned", "explain")]
    return []


def _explanation_steps(expl: dict) -> list[dict]:
    steps = [_s(c, "friendly", "explain") for c in _chunks(expl.get("explanation", ""))]

    for st in expl.get("steps") or []:
        title = (st.get("title") or "").strip()
        text = (st.get("explanation") or "").strip()
        speech = f"{title}. {text}" if title and text else (text or title)
        latex = st.get("latex")
        for i, chunk in enumerate(_chunks(speech)):
            first = i == 0
            steps.append(_s(chunk, "friendly",
                            "point_board" if (latex and first) else "explain",
                            ("write", latex) if (latex and first) else None))

    takeaway = (expl.get("key_takeaway") or "").strip()
    if takeaway:
        steps += [_s(c, "happy", "nod") for c in _chunks("À retenir : " + takeaway)]
    return steps


def _exercise_steps(ex: dict) -> list[dict]:
    steps = [_s("Voici un nouvel exercice. " + (ex.get("statement") or "Résous cette équation."),
                "friendly", "point_board", ("write", ex.get("equation_latex")))]
    if ex.get("hint"):
        steps.append(_s("Si tu bloques, voici un indice : " + ex["hint"], "encouraging", "explain"))
    steps.append(_s("À toi de jouer !", "encouraging", "idle"))
    return steps


def adapt_p2_result(raw: dict | None, assessment: dict | None = None) -> dict | None:
    """Return {"intent", "steps", "next_action"} or None when unusable."""
    if not raw:
        return None

    # already avatar-ready (a P2 that returns `steps` directly)
    if raw.get("steps") or raw.get("avatar_actions"):
        return raw

    expl, ex = raw.get("explanation"), raw.get("exercise")

    if isinstance(expl, dict) and (expl.get("explanation") or expl.get("steps")):
        steps = _reaction_steps(assessment) + _explanation_steps(expl)
        next_action = _NEXT.get(expl.get("next_action"), "wait_student_answer")
    elif isinstance(ex, dict) and ex.get("equation_latex"):
        steps = _exercise_steps(ex)
        next_action = "wait_student_answer"
    else:
        return None

    for i, s in enumerate(steps, start=1):
        s["id"] = i
    return {"intent": raw.get("intent"), "steps": steps, "next_action": next_action}