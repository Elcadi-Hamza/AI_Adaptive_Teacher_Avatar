from app.agents.state import TeacherState
from app.graph.workflow import assessment_node, route_intent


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
