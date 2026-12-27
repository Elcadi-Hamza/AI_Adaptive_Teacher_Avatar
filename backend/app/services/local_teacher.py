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
    # Preserve slash-prefixed commands for the avatar's math reader.
    text = re.sub(r"/(sqrt|qdrt|d?frac|tfrac)\b", lambda m: "\\" + m[1], text)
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

    elif intent == "clarify":
        if not solved:
            steps = [_step("Quelle étape veux-tu reprendre ? Rappelle-moi l’équation ou le passage qui te pose problème.", "friendly", "nod")]
        else:
            recap = _walkthrough(solved)
            reason = "Imagine une balance. Pour garder l’égalité, on fait la même opération des deux côtés."
            if solved["equation_type"] == "quadratic":
                reason = "On cherche les valeurs qui rendent cette égalité vraie. Le discriminant nous aide à compter les solutions réelles."
            match = re.search(r"étape *(\d+)|deuxième étape|seconde étape|troisième étape|première étape", message)
            if match:
                n = int(match[1][:3]) if match[1] else (3 if "troisième" in match[0] else 1 if "première" in match[0] else 2)
                if 1 <= n <= len(recap):
                    recap = recap[max(0,n-2):n]
            if "divis" in message:
                for i, step in enumerate(recap):
                    if "divisons" in step["speech"].lower():
                        reason = "Le nombre devant l’inconnue la multiplie. Pour l’isoler, on fait l’opération inverse des deux côtés."
                        recap = recap[max(0,i-1):i+2]
                        break
            steps = [_step("Reprenons doucement. " + reason, "encouraging", "nod")] + recap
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
        if re.search(r"[cç]a va|comment (vas|allez)|et (toi|vous)", message):
            text = "Très bien, merci ! Et toi, comment te sens-tu aujourd’hui ?"
            if re.search(r"bien|et (toi|vous)", message):
                text = "Ça va très bien, merci ! De quoi aimerais-tu parler ?"
        elif re.search(r"au revoir|à bientôt|bonne journée", message):
            text = "À bientôt ! Passe une bonne journée."
        elif "merci" in message:
            text = "Avec plaisir !"
        elif re.search(r"fatigu|stress|décourag", message):
            text = "On peut prendre le temps. Tu préfères faire une pause ou continuer doucement ?"
        elif re.search(r"bonjour|salut|hello|coucou|bonsoir|^hi\b", message):
            text = "Bonsoir !" if "bonsoir" in message else "Bonjour !"
            text += " Comment vas-tu aujourd’hui ?"
        else:
            text = "Je n’ai pas bien compris. Peux-tu préciser ce que tu veux dire ?"
        steps = [_step(text, "friendly", "nod")]
        next_action = "wait_student_answer"

    for i, s in enumerate(steps, start=1):
        s["id"] = i
    return {"intent": intent, "steps": steps, "next_action": next_action}
