import math

from app.core.schemas import AdaptiveDecision, SkillHistory


DIFFICULTY_LEVELS = ["beginner", "intermediate", "advanced"]
RECENT_ATTEMPTS_WINDOW = 3
PROMOTION_SCORE = 85
REGRESSION_SCORE = 50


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

    scores = _sanitize_scores(history.scores)
    attempts = len(scores)
    average = round(sum(scores) / attempts, 2) if scores else None
    mastery = _mastery_level(scores, average)
    current = history.current_difficulty
    recent_scores = scores[-RECENT_ATTEMPTS_WINDOW:]
    next_difficulty = _next_difficulty(
        current,
        average,
        recent_scores,
        attempts,
    )

    return AdaptiveDecision(
        skill=history.skill,
        attempts=attempts,
        average_score=average,
        mastery_level=mastery,
        current_difficulty=current,
        next_difficulty=next_difficulty,
    )


def _sanitize_scores(scores: list[float]) -> list[float]:
    return [
        max(0.0, min(100.0, score))
        for score in scores
        if math.isfinite(score)
    ]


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
    recent_scores: list[float],
    attempts: int,
) -> str:
    if current not in {"beginner", "intermediate", "advanced"}:
        current = "beginner"
    if average is None:
        return current

    index = DIFFICULTY_LEVELS.index(current)
    recent_failure = bool(recent_scores) and recent_scores[-1] < REGRESSION_SCORE
    recent_successes = (
        len(recent_scores) >= 2
        and all(score >= PROMOTION_SCORE for score in recent_scores[-2:])
    )

    if average < REGRESSION_SCORE or recent_failure:
        return DIFFICULTY_LEVELS[max(0, index - 1)]
    if average >= PROMOTION_SCORE and attempts >= 2 and recent_successes:
        return DIFFICULTY_LEVELS[min(len(DIFFICULTY_LEVELS) - 1, index + 1)]
    return current
