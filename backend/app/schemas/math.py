from pydantic import BaseModel, Field


class SolveRequest(BaseModel):
    # plain text ("2x+6=14") or LaTeX straight from P1's OCR
    equation: str = Field(min_length=1, max_length=200)
    variable: str | None = Field(default=None, max_length=5)


class MathStep(BaseModel):
    id: int
    description: str
    latex: str


class SolveResponse(BaseModel):
    equation: str
    equation_latex: str
    variable: str
    equation_type: str            # linear | quadratic | polynomial | trivial | other
    degree: int | None
    solution_type: str            # finite | no_solution | all_reals
    solutions: list[str]
    solutions_latex: list[str]
    solutions_numeric: list[float]
    steps: list[MathStep]


class VerifyStepRequest(BaseModel):
    previous_equation: str = Field(min_length=1, max_length=200)
    next_equation: str = Field(min_length=1, max_length=200)
    variable: str | None = Field(default=None, max_length=5)


class VerifyStepResponse(BaseModel):
    valid: bool
    error_type: str | None
    message: str
    previous_solutions: list[str]
    next_solutions: list[str]


class CheckAnswerRequest(BaseModel):
    equation: str = Field(min_length=1, max_length=200)
    student_answer: str = Field(default="", max_length=200)
    variable: str | None = Field(default=None, max_length=5)


class CheckAnswerResponse(BaseModel):
    correct: bool
    score: float | None           # 100 / 0 / null (could not be evaluated)
    error_type: str | None
    feedback: str
    expected_solutions: list[str]
    solution_type: str
    student_values: list[str]
