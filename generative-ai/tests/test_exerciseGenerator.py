from app.exercises.generator import ExerciseGenerator
from app.core.schemas import ExerciseRequest

generator = ExerciseGenerator()

exercise = generator.generate(
    ExerciseRequest(
        concept="Équation du premier degré",
        difficulty="beginner",
        original_equation="2x + 6 = 14"
    )
)

print(exercise.model_dump_json(indent=2))