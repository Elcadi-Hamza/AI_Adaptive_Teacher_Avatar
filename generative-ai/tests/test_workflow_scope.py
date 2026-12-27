from app.graph.workflow import teacher_graph
from app.class_scope import REFUSAL


def test_no_sports_even_in_direct_conversation():
    result = teacher_graph.invoke({"question": "Bonjour, qui a gagné la coupe du monde ?",
                                   "classroom_action": "conversation"})
    assert result["steps"][0]["speech"] == REFUSAL
    assert not result.get("exercise")
