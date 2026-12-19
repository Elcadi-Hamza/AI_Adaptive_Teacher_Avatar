import json

import pytest

from app.knowledge.evaluation import (
    DEFAULT_EVALUATION_PATH,
    evaluate_rag,
    load_evaluation_questions
)


class StubAgent:
    def __init__(self, responses):
        self.responses = responses

    def retrieve_knowledge(self, question):
        return self.responses[question]


def test_evaluate_rag_computes_hit_rate_mrr_and_false_positives():

    questions = [
        {
            "question": "q1",
            "expected_sources": ["a.pdf"]
        },
        {
            "question": "q2",
            "expected_sources": ["b.pdf"]
        },
        {
            "question": "q3",
            "expected_sources": ["a.pdf"]
        },
        {
            "question": "off-topic",
            "expected_sources": []
        },
        {
            "question": "off-topic-2",
            "expected_sources": []
        }
    ]
    agent = StubAgent({
        "q1": {
            "found": True,
            "documents": [
                {"source": "a.pdf"},
                {"source": "b.pdf"}
            ],
            "message": ""
        },
        "q2": {
            "found": True,
            "documents": [
                {"source": "c.pdf"},
                {"source": "b.pdf"}
            ],
            "message": ""
        },
        "q3": {
            "found": False,
            "documents": [],
            "message": "Aucune source pertinente trouvée."
        },
        "off-topic": {
            "found": False,
            "documents": [],
            "message": "Aucune source pertinente trouvée."
        },
        "off-topic-2": {
            "found": True,
            "documents": [{"source": "a.pdf"}],
            "message": ""
        }
    })

    report = evaluate_rag(agent, questions)

    assert report["total"] == 5
    assert report["answerable"] == 3
    assert report["hit_rate"] == round(2 / 3, 4)
    assert report["mrr"] == round((1 + 0.5 + 0) / 3, 4)
    assert report["negatives"] == 2
    assert report["false_positives"] == 1
    assert report["false_positive_rate"] == 0.5
    assert [result["hit"] for result in report["results"]] == [
        True, True, False, True, False
    ]


def test_load_evaluation_questions_reads_default_dataset():

    questions = load_evaluation_questions()

    assert len(questions) >= 5
    assert all("question" in item for item in questions)
    assert any(
        item.get("expected_sources") == []
        for item in questions
    )


def test_load_evaluation_questions_rejects_invalid_json(tmp_path):

    path = tmp_path / "questions.json"
    path.write_text("{invalid", encoding="utf-8")

    with pytest.raises(ValueError):
        load_evaluation_questions(path)


def test_load_evaluation_questions_rejects_invalid_shape(tmp_path):

    path = tmp_path / "questions.json"
    path.write_text(
        json.dumps({"questions": "invalid"}),
        encoding="utf-8"
    )

    with pytest.raises(ValueError):
        load_evaluation_questions(path)
