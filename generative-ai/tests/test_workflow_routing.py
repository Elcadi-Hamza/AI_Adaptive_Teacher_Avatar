from app.agents.state import TeacherState
from app.core.schemas import GeneratedExercise
import app.graph.workflow as workflow
from app.graph.workflow import (
    adaptive_learning_node,
    assessment_node,
    route_intent,
)


def test_evaluate_answer_routes_to_assessment():
    state: TeacherState = {"intent": "evaluate_answer"}

    assert route_intent(state) == "assessment"


def test_assessment_node_writes_result_to_state():
    state: TeacherState = {
        "equation": "2*x + 6 = 14",
        "student_answer": "x = 4",
        "skill": "isolate_variable",
    }

    result = assessment_node(state)

    assert result["assessment"]["status"] == "correct"
    assert result["assessment"]["score"] == 100
    assert result["verified_solution"] == "4"
    assert result["assessment_feedback"]


def test_adaptive_learning_node_updates_skill_history():
    result = adaptive_learning_node(
        {
            "skill": "isolate_variable",
            "difficulty": "beginner",
            "skill_history": [90],
            "assessment": {"score": 95},
        }
    )

    assert result["skill_history"] == [90, 95.0]
    assert result["mastery_level"] == "advanced"
    assert result["current_difficulty"] == "intermediate"


def test_exercise_node_calls_generator(monkeypatch):
    class FakeGenerator:
        def generate(self, request):
            assert request.concept == "isolate_variable"
            assert request.difficulty == "intermediate"
            assert request.original_equation == "2*x + 6 = 14"
            return GeneratedExercise(
                statement="Resous l'equation.",
                equation_latex="2x + 6 = 14",
                concept=request.concept,
                difficulty=request.difficulty,
                hint="Isole 2x.",
                expected_skill="isolate_variable",
            )

    monkeypatch.setattr(workflow, "exercise_generator", FakeGenerator())
    result = workflow.exercise_node(
        {
            "concept": "isolate_variable",
            "difficulty": "intermediate",
            "equation": "2*x + 6 = 14",
        }
    )

    assert result["exercise"]["concept"] == "isolate_variable"
    assert result["exercise"]["difficulty"] == "intermediate"
