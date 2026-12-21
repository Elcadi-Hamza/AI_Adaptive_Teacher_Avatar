from fastapi import APIRouter, HTTPException

from app.schemas.math import (
    CheckAnswerRequest, CheckAnswerResponse,
    SolveRequest, SolveResponse,
    VerifyStepRequest, VerifyStepResponse,
)
from app.services import math_service
from app.services.math_service import MathError

router = APIRouter(
    prefix="/math",
    tags=["Mathematics"]
)


def _http_error(e: MathError) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={"error_type": e.error_type, "message": e.message}
    )


@router.post("/solve", response_model=SolveResponse)
def solve(data: SolveRequest):
    try:
        return math_service.solve_equation(data.equation, data.variable)
    except MathError as e:
        raise _http_error(e)


@router.post("/verify-step", response_model=VerifyStepResponse)
def verify_step(data: VerifyStepRequest):
    try:
        return math_service.verify_step(
            data.previous_equation, data.next_equation, data.variable
        )
    except MathError as e:
        raise _http_error(e)


@router.post("/check-answer", response_model=CheckAnswerResponse)
def check_answer(data: CheckAnswerRequest):
    try:
        return math_service.check_answer(
            data.equation, data.student_answer, data.variable
        )
    except MathError as e:
        raise _http_error(e)
