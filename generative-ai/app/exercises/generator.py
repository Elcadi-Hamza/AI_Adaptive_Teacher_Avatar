from pathlib import Path
import re
import unicodedata

import ollama

from app.agents.assessment_agent import AssessmentAgent
from app.config.settings import settings
from app.core.schemas import (
    ExerciseRequest,
    GeneratedExercise
)


class ExerciseValidationError(ValueError):
    """Raised when an LLM-generated exercise is not pedagogically usable."""


class ExerciseGenerator:

    def __init__(self):

        self.model = settings.ollama_model

        self.prompt = Path(
            "app/prompts/exercise.txt"
        ).read_text(encoding="utf-8")
        self.assessment_agent = AssessmentAgent()

    def generate(self, request: ExerciseRequest):

        prompt = (
            self.prompt
            .replace("{concept}", request.concept)
            .replace("{original_equation}", request.original_equation or "")
            .replace("{difficulty}", request.difficulty)
        )

        response = ollama.chat(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            format=GeneratedExercise.model_json_schema(),
            options={"temperature": 0.2}
        )

        exercise = GeneratedExercise.model_validate_json(
            response.message.content
        )
        return self.validate_exercise(request, exercise)

    def validate_exercise(
        self,
        request: ExerciseRequest,
        exercise: GeneratedExercise,
    ) -> GeneratedExercise:
        """Validate structure, request consistency and mathematical validity."""

        if not exercise.statement.strip():
            raise ExerciseValidationError("The generated statement is empty.")
        if not exercise.hint.strip():
            raise ExerciseValidationError("The generated hint is empty.")
        if not exercise.expected_skill.strip():
            raise ExerciseValidationError("The generated skill is empty.")
        if exercise.difficulty != request.difficulty:
            raise ExerciseValidationError(
                "The generated difficulty does not match the requested difficulty."
            )
        if self._normalize_concept(exercise.concept) != self._normalize_concept(request.concept):
            raise ExerciseValidationError(
                "The generated concept does not match the requested concept."
            )

        equation = self._latex_to_sympy(exercise.equation_latex)
        verification = self.assessment_agent.verify_equation(equation)
        if verification.status != "verified" or not verification.solutions:
            raise ExerciseValidationError(
                "The generated equation is not a solvable single-variable equation."
            )

        if request.original_equation:
            original = self._latex_to_sympy(request.original_equation)
            if self._normalize_for_comparison(equation) == self._normalize_for_comparison(original):
                raise ExerciseValidationError(
                    "The generated exercise repeats the original equation."
                )
            original_verification = self.assessment_agent.verify_equation(original)
            if (
                original_verification.status == "verified"
                and sorted(verification.solutions)
                == sorted(original_verification.solutions)
            ):
                raise ExerciseValidationError(
                    "The generated exercise has the same mathematical solution as the original."
                )

        return exercise

    @staticmethod
    def _normalize_concept(concept: str) -> str:
        normalized = unicodedata.normalize("NFD", concept.strip().casefold())
        return "".join(char for char in normalized if not unicodedata.combining(char))

    @staticmethod
    def _latex_to_sympy(equation: str) -> str:
        """Convert the supported subset of LaTeX into Assessment syntax."""

        normalized = equation.strip().replace("$", "")
        normalized = re.sub(
            r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
            r"(\1)/(\2)",
            normalized,
        )
        for token, replacement in {
            r"\left": "",
            r"\right": "",
            r"\cdot": "*",
            r"\times": "*",
            r"\div": "/",
            r"\,": "",
        }.items():
            normalized = normalized.replace(token, replacement)
        return normalized.replace("{", "(").replace("}", ")")

    @staticmethod
    def _normalize_for_comparison(equation: str) -> str:
        return re.sub(r"\s+", "", equation).casefold()
