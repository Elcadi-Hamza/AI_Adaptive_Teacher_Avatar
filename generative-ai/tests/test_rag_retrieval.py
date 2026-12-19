import pytest

from app.agents.knowledge_agent import KnowledgeAgent
from app.core.schemas import KnowledgeDocument
from app.knowledge.retriever import KnowledgeRetriever
from app.knowledge.vector_store import VectorStore


class ConstantEmbeddingService:
    """Every text maps to the same unit vector (cosine score = 1.0)."""

    def __init__(self):
        self.query_calls = 0

    def embed_documents(self, texts):
        return [[1.0] + [0.0] * 383 for _ in texts]

    def embed_query(self, query):
        self.query_calls += 1
        return [1.0] + [0.0] * 383


class StubRetriever:
    def __init__(self, results=None):
        self.results = results or []
        self.questions = []

    def search(self, question):
        self.questions.append(question)
        return list(self.results)


def test_retriever_filters_results_below_score_threshold(
    tmp_path,
    fake_embeddings
):

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="threshold",
        embedding_service=ConstantEmbeddingService()
    )
    try:
        store.add_chunks([
            {
                "text": "Une equation contient une inconnue.",
                "metadata": {"source": "a.pdf", "page": 1, "chunk_index": 0}
            }
        ])

        retriever = KnowledgeRetriever(store=store, score_threshold=0.5)
        assert len(retriever.search("equation")) == 1

        retriever_high = KnowledgeRetriever(store=store, score_threshold=1.01)
        assert retriever_high.search("equation") == []

        assert retriever.search("equation", score_threshold=1.01) == []
    finally:
        store.close()


def test_retriever_returns_empty_list_for_blank_question(
    tmp_path,
    fake_embeddings
):

    embeddings = ConstantEmbeddingService()
    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="blank",
        embedding_service=embeddings
    )
    try:
        store.add_chunks([
            {
                "text": "Une equation contient une inconnue.",
                "metadata": {"source": "a.pdf", "page": 1, "chunk_index": 0}
            }
        ])
        retriever = KnowledgeRetriever(store=store)
        calls_before = embeddings.query_calls

        assert retriever.search("   ") == []
        assert embeddings.query_calls == calls_before
    finally:
        store.close()


def test_retriever_deduplicates_identical_chunk_texts(
    tmp_path,
    fake_embeddings
):

    store = VectorStore(
        qdrant_path=tmp_path / "qdrant",
        collection="dedup",
        embedding_service=ConstantEmbeddingService()
    )
    try:
        store.add_chunks([
            {
                "text": "Texte identique dans deux documents.",
                "metadata": {"source": "a.pdf", "page": 1, "chunk_index": 0}
            },
            {
                "text": "Texte identique dans deux documents.",
                "metadata": {"source": "b.pdf", "page": 2, "chunk_index": 0}
            }
        ])
        retriever = KnowledgeRetriever(store=store, score_threshold=0.0)

        results = retriever.search("texte identique")
        assert len(results) == 1
        assert results[0]["text"] == "Texte identique dans deux documents."
    finally:
        store.close()


def test_knowledge_agent_returns_workflow_compatible_contract():

    retriever = StubRetriever([
        {
            "text": "Une equation est une egalite.",
            "source": "course.pdf",
            "page": 2,
            "score": 0.91
        },
        {
            "text": "Passage sans source ni score.",
            "source": None,
            "page": None,
            "score": None
        }
    ])
    agent = KnowledgeAgent(retriever=retriever)

    result = agent.retrieve_knowledge("Qu'est-ce qu'une equation ?")

    assert result["found"] is True
    assert result["message"] == ""
    assert len(result["documents"]) == 2
    assert result["documents"][0] == {
        "text": "Une equation est une egalite.",
        "source": "course.pdf",
        "page": 2,
        "score": 0.91
    }
    assert result["documents"][1]["source"] == "document inconnu"
    assert result["documents"][1]["score"] is None

    for document in result["documents"]:
        KnowledgeDocument.model_validate(document)


def test_knowledge_agent_reports_missing_sources_cleanly():

    retriever = StubRetriever([])
    agent = KnowledgeAgent(retriever=retriever)

    result = agent.retrieve_knowledge("Question sans resultat")

    assert result == {
        "found": False,
        "documents": [],
        "message": "Aucune source pertinente trouvée."
    }


@pytest.mark.parametrize("question", ["", "   ", None])
def test_knowledge_agent_rejects_empty_questions(question):

    retriever = StubRetriever()
    agent = KnowledgeAgent(retriever=retriever)

    result = agent.retrieve_knowledge(question)

    assert result["found"] is False
    assert result["documents"] == []
    assert result["message"] == "Question vide."
    assert retriever.questions == []


def test_knowledge_agent_integrates_with_langgraph_knowledge_node(
    monkeypatch
):

    from app.graph import workflow

    retriever = StubRetriever([
        {
            "text": "Une equation du premier degre contient une inconnue.",
            "source": "equations_first_degree.pdf",
            "page": 1,
            "score": 0.88
        }
    ])
    agent = KnowledgeAgent(retriever=retriever)
    monkeypatch.setattr(workflow, "knowledge_agent", agent)

    result = workflow.knowledge_node({
        "question": "Qu'est-ce qu'une equation du premier degre ?"
    })

    assert result["knowledge_status"] == "found"
    assert result["knowledge_message"] == ""
    assert len(result["retrieved_documents"]) == 1
    assert result["retrieved_documents"][0]["source"] == (
        "equations_first_degree.pdf"
    )
    assert result["retrieved_documents"][0]["page"] == 1
    assert result["retrieved_documents"][0]["score"] == 0.88
