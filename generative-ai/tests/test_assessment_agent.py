from app.agents.assessment_agent import AssessmentAgent
from app.core.schemas import AssessmentRequest


def test_correct_equation_answer_is_accepted():
    result = AssessmentAgent().assess(
        AssessmentRequest(
            equation="2*x + 6 = 14",
            student_answer="x = 4",
            expected_skill="isolate_variable",
        )
    )

    assert result.status == "correct"
    assert result.score == 100
    assert result.correct_solution == ["4"]


def test_equivalent_answer_without_x_is_accepted():
    result = AssessmentAgent().assess(
        AssessmentRequest(
            equation="2*x + 6 = 14",
            student_answer="4",
            expected_skill="isolate_variable",
        )
    )

    assert result.status == "correct"


def test_wrong_answer_is_reported():
    result = AssessmentAgent().assess(
        AssessmentRequest(
            equation="2*x + 6 = 14",
            student_answer="x = 5",
            expected_skill="isolate_variable",
        )
    )

    assert result.status == "incorrect"
    assert result.score == 0
    assert result.error_type == "wrong_solution"


def test_empty_answer_is_ungradable():
    result = AssessmentAgent().assess(
        AssessmentRequest(
            equation="2*x + 6 = 14",
            student_answer="",
            expected_skill="isolate_variable",
        )
    )

    assert result.status == "ungradable"
    assert result.error_type == "empty_answer"


def test_invalid_equation_is_controlled():
    result = AssessmentAgent().assess(
        AssessmentRequest(
            equation="2*x + = 14",
            student_answer="x = 4",
            expected_skill="isolate_variable",
        )
    )

    assert result.status == "invalid_equation"
    assert result.error_type == "invalid_equation"
