"""Session-scoped teaching context using the existing chat log."""
import json
import re
import unicodedata

from app.models.chat import ChatMessage

MARKER = "\n[lesson-v2] "


def followup(text):
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    if re.search(r"\b(similaire|du meme (type|genre)|comme (celui|le precedent)|un autre exercice|encore un)\b", text):
        return "similar"
    if re.search(r"\b(re[ -]?expliqu\w*|reformul\w*|repren\w*|reprends?|repete\w*|refais|plus simplement|plus lentement|pas (bien |tout )?(compris|saisi)|comprends? (toujours )?(pas|rien)|explique\w* (encore|autrement)|pourquoi (tu|vous|on|avoir|as|divis\w*|soustrai\w*)|comment (tu|vous|as)|(?:la |cette )?etape (?:[0-9]+|suivante)|(?:premiere|deuxieme|seconde|troisieme|derniere) etape)\b", text):
        return "clarify"
    return None


def remember(speech, equation, steps):
    if not equation:
        return speech[:4000]
    lines = [s.board_action.latex[:200] for s in steps if s.board_action and s.board_action.latex]
    data = json.dumps({"equation": equation[:200], "board": lines[:10]}, ensure_ascii=False)
    return speech[:4000] + MARKER + data


def recall(db, student_id, session_ref, recent):
    if not session_ref:
        return {}
    row = db.query(ChatMessage).filter(
        ChatMessage.student_id == student_id, ChatMessage.session_ref == session_ref,
        ChatMessage.role == "assistant", ChatMessage.content.contains(MARKER),
    ).order_by(ChatMessage.id.desc()).first()
    if row:
        speech, _, raw = row.content.rpartition(MARKER)
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and isinstance(data.get("equation"), str):
                return {**data, "explanation": speech[:1600]}
        except ValueError:
            pass
    # Pre-patch user messages may already carry the OCR equation.
    for item in reversed(recent):
        if item["role"] == "user":
            match = re.search(r"\[équation: ([^\]]{1,200})\]", item["content"])
            if match:
                return {"equation": match[1]}
    return {}
