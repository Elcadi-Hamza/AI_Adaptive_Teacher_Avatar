"""Built-in Teacher + Behavior Controller (deterministic, no LLM).

Used when P2's workflow is not configured or fails, so the whole pipeline
(chat -> math -> avatar actions) always works for demos and tests.
It turns the verified SymPy result into AvatarAction steps in French.
"""
import re

_SPOKEN = [
    ("Δ", "delta"), ("²", " au carré"), ("√", "racine de "), ("±", " plus ou moins "),
    ("−", " moins "), ("≠", " différent de "), ("×", " fois "),
    ("=", " égale "), ("+", " plus "), (">", " supérieur à "), ("<", " inférieur à "),
    ("/", " sur "),
]


def speakable(text: str) -> str:
    """Make a sentence easy to read aloud by the TTS."""
    for old, new in _SPOKEN:
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text).strip()


def _say(value: str) -> str:
    v = value.replace("sqrt(", "racine de (").replace("/", " sur ")
    return "moins " + v[1:] if v.startswith("-") else v


def _step(speech, emotion="neutral", gesture="idle", board=None) -> dict:
    s = {"speech": speakable(speech), "emotion": emotion, "gesture": gesture}
    if board:
        s["board_action"] = {"type": board[0], "latex": board[1]}
    return s


def _solution_sentence(solved: dict) -> str:
    var, sols, kind = solved["variable"], solved["solutions"], solved["solution_type"]
    if kind == "no_solution":
        return "Cette équation n'a aucune solution réelle."
    if kind == "all_reals":
        return "Tout nombre réel est solution de cette équation."
    if len(sols) == 1:
        return f"La solution est {var} égal à {_say(sols[0])}."
    return "Les solutions sont " + " et ".join(f"{var} égal à {_say(s)}" for s in sols) + "."


def _solution_latex(solved: dict) -> str:
    var, kind = solved["variable"], solved["solution_type"]
    if kind == "no_solution":
        return "S = \\varnothing"
    if kind == "all_reals":
        return "S = \\mathbb{R}"
    return " \\;\\text{ou}\\; ".join(f"{var} = {s}" for s in solved["solutions_latex"])


def _walkthrough(solved: dict) -> list[dict]:
    steps = []
    for i, st in enumerate(solved["steps"]):
        if st["latex"].startswith("S ="):
            continue                      # the conclusion is added below
        if i == 0:
            steps.append(_step("Voici notre équation.", "neutral", "point_board", ("write", st["latex"])))
        else:
            steps.append(_step(st["description"], "friendly", "explain", ("write", st["latex"])))
    steps.append(_step(_solution_sentence(solved), "happy", "point_board", ("highlight", _solution_latex(solved))))
    return steps


def build_response(agent_input: dict) -> dict:
    intent = agent_input.get("intent_hint", "chat")
    solved = agent_input.get("verified_solution")
    assessment = agent_input.get("assessment")
    exercise = agent_input.get("exercise")
    message = (agent_input.get("user_question") or "").lower()

    if intent == "invalid_equation":
        steps = [_step(
            "Je n'arrive pas à lire cette équation. Peux-tu la réécrire, ou reprendre la photo ?",
            "concerned", "idle")]
        next_action = "wait_student_answer"

    elif intent == "explain_equation" and solved:
        steps = _walkthrough(solved)
        next_action = "generate_exercise"

    elif intent == "check_answer" and assessment and solved:
        var = solved["variable"]
        if assessment["correct"]:
            steps = [
                _step("Bravo, c'est la bonne réponse !", "happy", "nod",
                      ("highlight", _solution_latex(solved))),
                _step("Tu veux essayer un autre exercice ?", "friendly", "idle"),
            ]
            next_action = "generate_exercise"
        elif assessment["score"] is None:
            if assessment["error_type"] == "empty_answer":
                text = f"Je n'ai pas reçu de réponse. Écris ta solution, par exemple {var} égal 4."
            else:
                text = f"Je n'ai pas compris ta réponse. Écris la valeur de {var}, par exemple {var} égal 4."
            steps = [_step(text, "friendly", "idle")]
            next_action = "wait_student_answer"
        else:
            steps = [
                _step(assessment["feedback"], "concerned", "explain"),
                _step("Regardons la correction ensemble.", "encouraging", "point_board"),
            ] + _walkthrough(solved)
            next_action = "generate_exercise"

    elif intent == "generate_exercise" and exercise:
        q = exercise["questions"][0]
        steps = [
            _step("Voici un nouvel exercice. Résous cette équation.", "friendly", "point_board",
                  ("write", q["equation_latex"])),
            _step("À toi de jouer !", "encouraging", "idle"),
        ]
        next_action = "wait_student_answer"

    else:
        intent = "chat"
        greeting = "Bonjour ! " if re.search(r"bonjour|salut|hello|coucou|bonsoir", message) else ""
        steps = [_step(
            greeting + "Je peux t'aider à résoudre des équations. Écris-en une, prends-la en photo, "
                       "ou demande-moi un exercice.",
            "friendly", "wave" if greeting else "idle")]
        next_action = "wait_student_answer"

    for i, s in enumerate(steps, start=1):
        s["id"] = i
    return {"intent": intent, "steps": steps, "next_action": next_action}