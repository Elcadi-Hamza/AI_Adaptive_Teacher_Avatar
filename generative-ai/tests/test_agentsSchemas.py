from app.core.schemas import TeachingStep, TeacherResponse

response = TeacherResponse(
    explanation="Pour résoudre cette équation...",
    steps=[
        TeachingStep(
            title="Première étape",
            explanation="Soustraire 6 des deux côtés",
            latex="2x=8"
        )
    ],
    sources=[],
    key_takeaway="x = 4",
    next_action="finish"
)

print(response.model_dump_json(indent=2))