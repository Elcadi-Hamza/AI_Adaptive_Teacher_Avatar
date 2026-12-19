from app.agents.state import TeacherState


def test_teacher_state_keeps_existing_and_assessment_fields():
    annotations = TeacherState.__annotations__

    for field in (
        "question",
        "intent",
        "equation",
        "verified_solution",
        "retrieved_documents",
        "explanation",
        "exercise",
        "error",
    ):
        assert field in annotations

    for field in (
        "student_answer",
        "concept",
        "skill",
        "difficulty",
        "assessment",
        "mastery",
        "adaptive_decision",
        "supervisor_decision",
        "error_code",
        "error_details",
    ):
        assert field in annotations
