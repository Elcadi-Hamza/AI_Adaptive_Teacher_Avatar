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