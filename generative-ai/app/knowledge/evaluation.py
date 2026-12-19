import argparse
import json
from pathlib import Path

from app.agents.knowledge_agent import KnowledgeAgent
from app.config.settings import PROJECT_ROOT


DEFAULT_EVALUATION_PATH = (
    PROJECT_ROOT / "data" / "evaluation" / "rag_questions.json"
)


def load_evaluation_questions(
    questions_path: str | Path | None = None
) -> list[dict]:

    path = Path(questions_path or DEFAULT_EVALUATION_PATH)

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid evaluation JSON: {path}") from exc

    questions = payload.get("questions", [])
    if not isinstance(questions, list):
        raise ValueError("Evaluation 'questions' field must be a list.")
    return questions


def evaluate_rag(agent, questions: list[dict]) -> dict:

    results = []
    answerable = 0
    hits = 0
    reciprocal_ranks = []
    negatives = 0
    false_positives = 0

    for item in questions:
        question = item["question"]
        expected_sources = set(item.get("expected_sources", []))
        response = agent.retrieve_knowledge(question)
        documents = response.get("documents", [])
        sources = [document.get("source") for document in documents]

        if expected_sources:
            answerable += 1
            rank = next(
                (
                    index
                    for index, source in enumerate(sources, start=1)
                    if source in expected_sources
                ),
                None
            )
            hit = rank is not None
            if hit:
                hits += 1
                reciprocal_ranks.append(1 / rank)
            else:
                reciprocal_ranks.append(0.0)
            false_positive = False
        else:
            negatives += 1
            hit = not documents
            false_positive = bool(documents)
            if false_positive:
                false_positives += 1

        results.append({
            "question": question,
            "expected_sources": sorted(expected_sources),
            "found": response.get("found", False),
            "sources": sources,
            "hit": hit,
            "false_positive": false_positive
        })

    return {
        "total": len(questions),
        "answerable": answerable,
        "hit_rate": round(hits / answerable, 4) if answerable else 0.0,
        "mrr": (
            round(sum(reciprocal_ranks) / len(reciprocal_ranks), 4)
            if reciprocal_ranks
            else 0.0
        ),
        "negatives": negatives,
        "false_positives": false_positives,
        "false_positive_rate": (
            round(false_positives / negatives, 4) if negatives else 0.0
        ),
        "results": results
    }


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Evaluate RAG retrieval on the French math question set."
    )
    parser.add_argument(
        "--questions-path",
        default=None,
        help="Path to the evaluation questions JSON file."
    )
    args = parser.parse_args()

    questions = load_evaluation_questions(args.questions_path)
    agent = KnowledgeAgent()

    try:
        report = evaluate_rag(agent, questions)
    finally:
        agent.retriever.store.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
