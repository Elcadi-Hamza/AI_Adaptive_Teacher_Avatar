from app.agents.state import TeacherState
from app.core.schemas import GeneratedExercise
from app.exercises.generator import ExerciseValidationError
import app.graph.workflow as workflow
from app.graph.workflow import (
    adaptive_learning_node,
    assessment_node,
    configure_agentic_agents,
    configure_knowledge_agent,
    knowledge_node,
    progress_node,
    route_intent,
)


def test_evaluate_answer_routes_to_assessment():
    state: TeacherState = {"intent": "evaluate_answer"}

    assert route_intent(state) == "assessment"


def test_math_verification_flag_routes_any_intent_to_assessment():
    state: TeacherState = {
        "intent": "explain",
        "supervisor_decision": {
            "required_agents": ["teacher"],
            "requires_math_verification": True,
        },
    }

    assert route_intent(state) == "assessment"


def test_supervisor_error_routes_to_terminal_error_path():
    state: TeacherState = {"intent": "error"}

    assert route_intent(state) == "error"


def test_supervisor_agent_can_be_injected(monkeypatch):
    class FakeSupervisor:
        def decide(self, question):
            assert question == "Explain this"
            return type(
                "Decision",
                (),
                {
                    "intent": "explain",
                    "model_dump": lambda self: {
                        "intent": "explain",
                        "required_agents": ["teacher"],
                        "requires_math_verification": False,
                    },
                },
            )()

    monkeypatch.setattr(workflow, "supervisor", workflow.supervisor)
    configure_agentic_agents(supervisor_agent=FakeSupervisor())

    result = workflow.supervisor_node({"question": "Explain this"})

    assert result["intent"] == "explain"
    assert result["supervisor_decision"]["required_agents"] == ["teacher"]


def test_explain_routes_to_knowledge_when_selected_by_supervisor():
    state: TeacherState = {
        "intent": "explain",
        "supervisor_decision": {"required_agents": ["knowledge", "teacher"]},
    }

    assert route_intent(state) == "knowledge"


def test_explain_can_route_directly_to_teacher_without_knowledge():
    state: TeacherState = {
        "intent": "explain",
        "supervisor_decision": {"required_agents": ["teacher"]},
    }

    assert route_intent(state) == "teacher"


def test_knowledge_node_is_safe_without_rag_agent(monkeypatch):
    monkeypatch.setattr(workflow, "knowledge_agent", None)

    result = knowledge_node({"question": "What is an equation?"})

    assert result["retrieved_documents"] == []
    assert result["knowledge_status"] == "not_configured"
    assert result["error_code"] == "knowledge_agent_not_configured"


def test_knowledge_agent_is_injected_through_port(monkeypatch):
    class FakeKnowledgeAgent:
        def retrieve_knowledge(self, question):
            assert question == "What is an equation?"
            return {
                "found": True,
                "documents": [{"text": "definition"}],
            }

    monkeypatch.setattr(workflow, "knowledge_agent", None)
    configure_knowledge_agent(FakeKnowledgeAgent())

    result = knowledge_node({"question": "What is an equation?"})

    assert result["knowledge_status"] == "found"
    assert result["retrieved_documents"] == [{
        "text": "definition",
        "source": None,
        "page": None,
        "score": None,
    }]
    monkeypatch.setattr(workflow, "knowledge_agent", None)


def test_knowledge_node_normalizes_the_rag_document_contract(monkeypatch):
    class FakeKnowledgeAgent:
        def retrieve_knowledge(self, _question):
            return {
                "found": True,
                "documents": [{
                    "text": "Une equation contient une inconnue.",
                    "source": "algebra.pdf",
                    "page": 4,
                    "score": 0.91,
                }],
                "message": "Source trouvee.",
            }

    monkeypatch.setattr(workflow, "knowledge_agent", FakeKnowledgeAgent())

    result = knowledge_node({"question": "Qu'est-ce qu'une equation ?"})

    assert result["knowledge_status"] == "found"
    assert result["knowledge_message"] == "Source trouvee."
    assert result["retrieved_documents"][0]["source"] == "algebra.pdf"
    assert result["retrieved_documents"][0]["page"] == 4
    assert result["retrieved_documents"][0]["score"] == 0.91
    monkeypatch.setattr(workflow, "knowledge_agent", None)


def test_knowledge_node_rejects_malformed_documents(monkeypatch):
    class MalformedKnowledgeAgent:
        def retrieve_knowledge(self, _question):
            return {"found": True, "documents": ["not a document"]}

    monkeypatch.setattr(workflow, "knowledge_agent", MalformedKnowledgeAgent())

    result = knowledge_node({"question": "What is an equation?"})

    assert result["knowledge_status"] == "error"
    assert result["error_code"] == "knowledge_agent_failed"
    monkeypatch.setattr(workflow, "knowledge_agent", None)


def test_knowledge_failure_is_structured(monkeypatch):
    class FailingKnowledgeAgent:
        def retrieve_knowledge(self, _question):
            raise ConnectionError("RAG unavailable")

    monkeypatch.setattr(workflow, "knowledge_agent", FailingKnowledgeAgent())

    result = knowledge_node({"question": "What is an equation?"})

    assert result["knowledge_status"] == "error"
    assert result["error_code"] == "knowledge_agent_failed"
    monkeypatch.setattr(workflow, "knowledge_agent", None)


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


def test_teacher_failure_is_structured(monkeypatch):
    class FailingTeacher:
        def teach(self, **_kwargs):
            raise ConnectionError("LLM unavailable")

    monkeypatch.setattr(workflow, "teacher", FailingTeacher())

    result = workflow.teacher_node({"question": "Explain x = 4"})

    assert result["error_code"] == "teacher_generation_failed"


def test_assessment_failure_is_structured(monkeypatch):
    class FailingAssessment:
        def assess(self, _request):
            raise RuntimeError("assessment unavailable")

    monkeypatch.setattr(workflow, "assessment", FailingAssessment())

    result = assessment_node({"equation": "x = 4"})

    assert result["error_code"] == "assessment_failed"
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


def test_exercise_node_exposes_validation_failure_reason(monkeypatch):
    class InvalidGenerator:
        def generate(self, _request):
            raise ExerciseValidationError(
                "The generated concept does not match the requested concept."
            )

    monkeypatch.setattr(workflow, "exercise_generator", InvalidGenerator())
    result = workflow.exercise_node({
        "concept": "equations du premier degré",
        "difficulty": "beginner",
    })

    assert result["error_code"] == "exercise_generation_failed"
    assert result["error_details"] == {
        "type": "ExerciseValidationError",
        "message": "The generated concept does not match the requested concept.",
    }


def test_progress_node_emits_p3_compatible_record():
    result = progress_node(
        {
            "student_id": "student-42",
            "session_id": 7,
            "skill": "isolate_variable",
            "concept": "first_degree_equation",
            "difficulty": "beginner",
            "assessment": {
                "score": 100,
                "error_type": None,
            },
            "mastery": {
                "mastery_level": "advanced",
                "attempts": 2,
            },
        }
    )

    assert result["progress_record"] == {
        "student_id": "student-42",
        "session_id": 7,
        "skill": "isolate_variable",
        "topic": "first_degree_equation",
        "score": 100.0,
        "mastery_level": "advanced",
        "difficulty": "beginner",
        "error_type": None,
        "attempts": 2,
    }
