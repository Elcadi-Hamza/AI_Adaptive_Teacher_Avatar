from types import SimpleNamespace

import app.graph.workflow as workflow
from app.core.schemas import AssessmentResult, TeacherResponse


def fake_teacher_response():
    return TeacherResponse(
        explanation="Explication de test.",
        steps=[],
        sources=[],
        key_takeaway="Test",
        next_action="finish",
    )


def test_explanation_workflow_uses_teacher_without_rag(monkeypatch):
    class FakeSupervisor:
        def decide(self, _question):
            return SimpleNamespace(
                intent="explain",
                required_agents=["teacher"],
                requires_math_verification=False,
                model_dump=lambda: {
                    "intent": "explain",
                    "required_agents": ["teacher"],
                    "requires_math_verification": False,
                },
            )

    class FakeTeacher:
        def teach(self, **_kwargs):
            return fake_teacher_response()

    monkeypatch.setattr(workflow, "supervisor", FakeSupervisor())
    monkeypatch.setattr(workflow, "teacher", FakeTeacher())

    result = workflow.teacher_graph.invoke({
        "question": "Explique une equation.",
    })

    assert result["intent"] == "explain"
    assert result["explanation"]["key_takeaway"] == "Test"


def test_evaluation_workflow_runs_all_agentic_nodes(monkeypatch):
    class FakeSupervisor:
        def decide(self, _question):
            return SimpleNamespace(
                intent="evaluate_answer",
                required_agents=[],
                requires_math_verification=True,
                model_dump=lambda: {
                    "intent": "evaluate_answer",
                    "required_agents": [],
                    "requires_math_verification": True,
                },
            )

    class FakeAssessment:
        def assess(self, _request):
            return AssessmentResult(
                status="correct",
                score=100,
                student_answer="x = 4",
                correct_solution=["4"],
                feedback="Bonne réponse.",
                skill="isolate_variable",
            )

    class FakeTeacher:
        def teach(self, **_kwargs):
            return fake_teacher_response()

    monkeypatch.setattr(workflow, "supervisor", FakeSupervisor())
    monkeypatch.setattr(workflow, "assessment", FakeAssessment())
    monkeypatch.setattr(workflow, "teacher", FakeTeacher())

    result = workflow.teacher_graph.invoke({
        "question": "Est-ce correct ?",
        "equation": "2*x + 6 = 14",
        "student_answer": "x = 4",
        "skill": "isolate_variable",
        "difficulty": "beginner",
    })

    assert result["assessment"]["status"] == "correct"
    assert result["mastery"]["attempts"] == 1
    assert result["progress_record"]["score"] == 100.0
    assert result["explanation"]["key_takeaway"] == "Test"
