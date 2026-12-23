from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.core.schemas import ExerciseRequest, GeneratedExercise
from app.exercises.generator import ExerciseGenerator, ExerciseValidationError


def _request():
    return ExerciseRequest(
        concept="équation du premier degré",
        difficulty="beginner",
        original_equation="2x + 6 = 14",
    )


def _exercise(**changes):
    values = {
        "statement": "Résous l'équation.",
        "equation_latex": "3x + 6 = 15",
        "concept": "équation du premier degré",
        "difficulty": "beginner",
        "hint": "Isole x progressivement.",
        "expected_skill": "Résoudre une équation du premier degré",
    }
    values.update(changes)
    return GeneratedExercise(**values)


def test_generate_preserves_json_schema_braces_in_prompt():
    response = SimpleNamespace(
        message=SimpleNamespace(
            content=(
                '{"statement":"Résous l\'équation.",'
                '"equation_latex":"3x + 6 = 15",'
                '"concept":"équation du premier degré",'
                '"difficulty":"beginner",'
                '"hint":"Isole x progressivement.",'
                '"expected_skill":"Résoudre une équation du premier degré"}'
            )
        )
    )

    with patch("app.exercises.generator.ollama.chat", return_value=response) as chat:
        exercise = ExerciseGenerator().generate(
            _request()
        )

    assert exercise.difficulty == "beginner"
    assert exercise.concept == "équation du premier degré"
    prompt = chat.call_args.kwargs["messages"][0]["content"]
    assert "2x + 6 = 14" in prompt
    assert '{\n  "statement"' in prompt


def test_validate_exercise_rejects_invalid_equation():
    with pytest.raises(ExerciseValidationError, match="solvable"):
        ExerciseGenerator().validate_exercise(
            _request(), _exercise(equation_latex="not an equation")
        )


def test_validate_exercise_rejects_repeated_original_equation():
    with pytest.raises(ExerciseValidationError, match="repeats"):
        ExerciseGenerator().validate_exercise(
            _request(), _exercise(equation_latex="2x + 6 = 14")
        )


def test_validate_exercise_rejects_equivalent_original_equation():
    with pytest.raises(ExerciseValidationError, match="same mathematical solution"):
        ExerciseGenerator().validate_exercise(
            _request(),
            _exercise(equation_latex=r"\frac{2x + 6}{2} = \frac{14}{2}"),
        )


def test_validate_exercise_rejects_wrong_difficulty():
    with pytest.raises(ExerciseValidationError, match="difficulty"):
        ExerciseGenerator().validate_exercise(
            _request(), _exercise(difficulty="advanced")
        )


def test_validate_exercise_accepts_concept_with_different_accents():
    request = ExerciseRequest(
        concept="equations du premier degré",
        difficulty="beginner",
    )

    exercise = ExerciseGenerator().validate_exercise(
        request,
        _exercise(concept="équations du premier degré"),
    )

    assert exercise.concept == "équations du premier degré"


def test_validate_exercise_rejects_different_concept():
    with pytest.raises(ExerciseValidationError, match="concept"):
        ExerciseGenerator().validate_exercise(
            _request(), _exercise(concept="fractions")
        )
