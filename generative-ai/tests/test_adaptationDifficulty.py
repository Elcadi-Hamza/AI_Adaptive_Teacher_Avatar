from app.exercises.adaptation import recommend_difficulty

assert recommend_difficulty(
    [30, 40, 45], "beginner"
) == "beginner"

assert recommend_difficulty(
    [60, 70, 75], "beginner"
) == "intermediate"

assert recommend_difficulty(
    [90, 85, 95], "intermediate"
) == "advanced"

print("Adaptive learning tests passed!")