from langgraph.graph import StateGraph, START, END

from app.agents.state import TeacherState
from app.agents.supervisor import SupervisorAgent
from app.agents.teacher_agent import TeacherAgent
from app.agents.assessment_agent import AssessmentAgent
from app.core.schemas import AssessmentRequest

supervisor = SupervisorAgent()
knowledge = None
teacher = TeacherAgent()
assessment = AssessmentAgent()

def supervisor_node(state: TeacherState):

    decision = supervisor.decide(
        state["question"]
    )

    return {
        "intent": decision.intent,
        "supervisor_decision": decision.model_dump()
    }

def knowledge_node(state: TeacherState):
    global knowledge

    if knowledge is None:
        from app.agents.knowledge_agent import KnowledgeAgent

        knowledge = KnowledgeAgent()

    result = knowledge.retrieve_knowledge(
        state["question"]
    )

    return {
        "retrieved_documents": result["documents"]
    }

def teacher_node(state: TeacherState):

    response = teacher.teach(
        question=state["question"],
        equation=state.get("equation", ""),
        verified_solution=state.get(
            "verified_solution",
            "Non fournie"
        ),
        student_level=state.get(
            "student_level",
            "beginner"
        ),
        retrieved_documents=state.get(
            "retrieved_documents",
            []
        )
    )

    return {
        "explanation": response.model_dump()
    }


def assessment_node(state: TeacherState):
    result = assessment.assess(
        AssessmentRequest(
            equation=state.get("equation", ""),
            student_answer=state.get("student_answer", ""),
            expected_skill=state.get("skill", "unknown"),
            concept=state.get("concept"),
        )
    )

    return {
        "assessment": result.model_dump(),
        "verified_solution": ", ".join(result.correct_solution),
    }

def route_intent(state: TeacherState):

    intent = state["intent"]

    if intent == "search_knowledge":
        return "knowledge"

    if intent in {"explain", "clarify"}:
        return "knowledge"

    if intent == "generate_exercise":
        return "exercise"

    if intent == "evaluate_answer":
        return "assessment"

    return "end"

def exercise_node(state: TeacherState):

    return {
        "exercise": {
            "status": "pending",
            "message": "Exercise generator integration pending"
        }
    }

builder = StateGraph(TeacherState)

builder.add_node("supervisor", supervisor_node)
builder.add_node("knowledge", knowledge_node)
builder.add_node("teacher", teacher_node)
builder.add_node("exercise", exercise_node)
builder.add_node("assessment", assessment_node)

builder.add_edge(START, "supervisor")

builder.add_conditional_edges(
    "supervisor",
    route_intent,
    {
        "knowledge": "knowledge",
        "exercise": "exercise",
        "assessment": "assessment",
        "end": END
    }
)

builder.add_edge("knowledge", "teacher")
builder.add_edge("teacher", END)
builder.add_edge("exercise", END)
builder.add_edge("assessment", END)

teacher_graph = builder.compile()
