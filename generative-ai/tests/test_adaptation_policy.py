from app.core.schemas import SkillHistory
from app.exercises.adaptation import recommend_skill_difficulty


def test_low_scores_keep_beginner_difficulty_and_beginner_mastery():
    decision = recommend_skill_difficulty(
        SkillHistory(
            skill="isolate_variable",
            scores=[30, 40],
            current_difficulty="beginner",
        )
    )

    assert decision.attempts == 2
    assert decision.average_score == 35
    assert decision.mastery_level == "beginner"
    assert decision.next_difficulty == "beginner"


def test_consistent_success_increases_difficulty():
    decision = recommend_skill_difficulty(
        SkillHistory(
            skill="isolate_variable",
            scores=[90, 95],
            current_difficulty="beginner",
        )
    )

    assert decision.mastery_level == "advanced"
    assert decision.next_difficulty == "intermediate"


def test_no_history_keeps_current_difficulty():
    decision = recommend_skill_difficulty(
        SkillHistory(
            skill="isolate_variable",
            current_difficulty="intermediate",
        )
    )

    assert decision.attempts == 0
    assert decision.mastery_level == "unknown"
    assert decision.next_difficulty == "intermediate"
