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


def test_recent_failure_prevents_promotion_and_regresses_difficulty():
    decision = recommend_skill_difficulty(
        SkillHistory(
            skill="isolate_variable",
            scores=[95, 95, 30],
            current_difficulty="advanced",
        )
    )

    assert decision.average_score == 73.33
    assert decision.next_difficulty == "intermediate"


def test_promotion_requires_two_recent_successes():
    decision = recommend_skill_difficulty(
        SkillHistory(
            skill="isolate_variable",
            scores=[100, 40, 100],
            current_difficulty="beginner",
        )
    )

    assert decision.next_difficulty == "beginner"


def test_scores_are_clamped_and_non_finite_values_are_ignored():
    decision = recommend_skill_difficulty(
        SkillHistory(
            skill="isolate_variable",
            scores=[120, -10, float("nan")],
            current_difficulty="beginner",
        )
    )

    assert decision.attempts == 2
    assert decision.average_score == 50
    assert decision.mastery_level == "developing"
