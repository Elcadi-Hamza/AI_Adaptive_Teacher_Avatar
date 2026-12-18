from pathlib import Path
import ollama

from app.config.settings import settings
from app.core.schemas import (
    ExerciseRequest,
    GeneratedExercise
)

class ExerciseGenerator:

    def __init__(self):

        self.model = settings.ollama_model

        self.prompt = Path(
            "app/prompts/exercise.txt"
        ).read_text(encoding="utf-8")

    def generate(self, request: ExerciseRequest):

        prompt = self.prompt.format(
            concept=request.concept,
            original_equation=request.original_equation or "",
            difficulty=request.difficulty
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

        return GeneratedExercise.model_validate_json(
            response.message.content
        )