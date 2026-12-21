from app.services.chat_service import _validated_sources


def test_drops_teacher_citations_when_no_documents_were_retrieved():
    result = {
        "explanation": {
            "sources": [
                {
                    "document": "Aucun document n'est fourni.",
                    "page": 1,
                    "excerpt": "citation inventée",
                }
            ]
        },
        "retrieved_documents": [],
    }

    assert _validated_sources(result) is None


def test_source_must_match_retrieved_document_and_uses_retrieved_excerpt():
    retrieved_text = "  Définition   vérifiée dans le cours. " + ("Texte utile. " * 30)
    result = {
        "explanation": {
            "sources": [
                {
                    "document": "equations.pdf",
                    "page": 2,
                    "excerpt": "Texte différent inventé par le modèle.",
                },
                {
                    "document": "autre.pdf",
                    "page": 2,
                    "excerpt": "citation non récupérée",
                },
                {
                    "document": "equations.pdf",
                    "page": 3,
                    "excerpt": "mauvaise page",
                },
            ]
        },
        "retrieved_documents": [
            {
                "source": "equations.pdf",
                "page": 2,
                "text": retrieved_text,
            }
        ],
    }

    sources = _validated_sources(result)

    assert len(sources) == 1
    assert sources[0]["document"] == "equations.pdf"
    assert sources[0]["page"] == 2
    assert sources[0]["excerpt"].startswith("Définition vérifiée dans le cours.")
    assert "Texte différent inventé" not in sources[0]["excerpt"]
    assert len(sources[0]["excerpt"]) <= 240
    assert sources[0]["excerpt"].endswith("…")
