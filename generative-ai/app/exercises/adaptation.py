import math

from app.core.schemas import AdaptiveDecision, SkillHistory


def recommend_difficulty(
    scores: list[float],
    current_level: str
) -> str:

    if not scores:
        return current_level

    average = sum(scores) / len(scores)

    if average < 50:
        return "beginner"

    if average < 80:
        return "intermediate"

    return "advanced"


def recommend_skill_difficulty(history: SkillHistory) -> AdaptiveDecision:
    """Compute mastery and next difficulty for one skill.

    The policy is deterministic and deliberately independent from the LLM and
    database. Persistence can be added later without changing this contract.
    """

    scores = [
        max(0.0, min(100.0, score))
        for score in history.scores
        if math.isfinite(score)
    ]
    attempts = len(scores)
    average = round(sum(scores) / attempts, 2) if scores else None
    mastery = _mastery_level(scores, average)
    current = history.current_difficulty
    next_difficulty = _next_difficulty(current, average, attempts)

    return AdaptiveDecision(
        skill=history.skill,
        attempts=attempts,
        average_score=average,
        mastery_level=mastery,
        current_difficulty=current,
        next_difficulty=next_difficulty,
    )


def _mastery_level(
    scores: list[float],
    average: float | None,
) -> str:
    if average is None or len(scores) < 2:
        return "unknown"
    if average < 50:
        return "beginner"
    if average < 70:
        return "developing"
    if average < 85:
        return "intermediate"
    if average < 95:
        return "advanced"
    if len(scores) >= 5:
        return "mastered"
    return "advanced"


def _next_difficulty(
    current: str,
    average: float | None,
    attempts: int,
) -> str:
    if current not in {"beginner", "intermediate", "advanced"}:
        current = "beginner"
    if average is None:
        return current

    levels = ["beginner", "intermediate", "advanced"]
    index = levels.index(current)
    if average < 50:
        return levels[max(0, index - 1)]
    if average >= 85 and attempts >= 2:
        return levels[min(len(levels) - 1, index + 1)]
    return current
