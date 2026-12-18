from pathlib import Path
import ollama

from app.config.settings import settings
from app.core.schemas import TeacherResponse


PROMPT_PATH = Path("app/prompts/teacher.txt")


class TeacherAgent:

    def __init__(self):

        self.model = settings.ollama_model

        self.prompt_template = PROMPT_PATH.read_text(
            encoding="utf-8"
        )

    def teach(
        self,
        question: str,
        equation: str,
        verified_solution: str,
        student_level: str,
        retrieved_documents: list[dict],
        assessment_feedback: str = ""
    ) -> TeacherResponse:

        context = "\n\n".join(
            f"""
            Source: {doc['source']}
            Page: {doc['page']}
            Contenu: {doc['text']}
            """
            for doc in retrieved_documents
        )

        prompt = self.prompt_template.format(
            student_level=student_level,
            question=question,
            equation=equation,
            verified_solution=verified_solution,
            assessment_feedback=assessment_feedback,
            retrieved_context=context
        )

        response = ollama.chat(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            format=TeacherResponse.model_json_schema(),
            options={
                "temperature": 0.2
            }
        )

        return TeacherResponse.model_validate_json(
            response.message.content
        )
