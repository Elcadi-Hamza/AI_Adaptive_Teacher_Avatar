DIFFICULTY_ORDER = ["beginner", "intermediate", "advanced"]


def fallback_next_difficulty(
    difficulty: str,
    mastery_level: str,
    score: float | None,
) -> str:
    """Only used when P2 does not send next_difficulty.

    P2's Adaptive Learning stays the source of truth.
    """
    idx = DIFFICULTY_ORDER.index(difficulty)

    if score is None:
        return difficulty
    if score < 50:
        idx = max(idx - 1, 0)
    elif score >= 80 and mastery_level in ("advanced", "mastered"):
        idx = min(idx + 1, len(DIFFICULTY_ORDER) - 1)

    return DIFFICULTY_ORDER[idx]