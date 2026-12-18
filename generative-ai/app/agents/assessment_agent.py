from __future__ import annotations

from sympy import Eq, Symbol, simplify, solve
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.core.schemas import (
    AssessmentRequest,
    AssessmentResult,
    MathVerification,
)


class AssessmentAgent:
    """Evaluate elementary equations without delegating correctness to an LLM."""

    _variable = Symbol("x")
    _transformations = standard_transformations + (
        convert_xor,
        implicit_multiplication_application,
    )

    def verify_equation(self, equation: str) -> MathVerification:
        """Parse and solve a single-variable equation with SymPy."""

        try:
            left_text, right_text = self._split_equation(equation)
            left = self._parse_expression(left_text)
            right = self._parse_expression(right_text)
            solutions = solve(Eq(left, right), self._variable)

            return MathVerification(
                equation=equation,
                normalized_equation=f"{left} = {right}",
                solutions=[str(simplify(solution)) for solution in solutions],
                status="verified",
            )
        except ValueError as exc:
            return MathVerification(
                equation=equation,
                status="invalid",
                error=str(exc),
            )
        except Exception as exc:
            return MathVerification(
                equation=equation,
                status="unsupported",
                error=str(exc),
            )

    def assess(self, request: AssessmentRequest) -> AssessmentResult:
        """Compare a student's answer with the SymPy solution."""

        verification = self.verify_equation(request.equation)

        if verification.status != "verified":
            return AssessmentResult(
                status="invalid_equation",
                student_answer=request.student_answer,
                feedback="L'équation ne peut pas être évaluée automatiquement.",
                skill=request.expected_skill,
                error_type="invalid_equation",
            )

        if not request.student_answer.strip():
            return AssessmentResult(
                status="ungradable",
                student_answer=request.student_answer,
                correct_solution=verification.solutions,
                feedback="Aucune réponse n'a été fournie.",
                skill=request.expected_skill,
                error_type="empty_answer",
            )

        try:
            student_values = self._student_values(request.student_answer)
        except Exception:
            return AssessmentResult(
                status="ungradable",
                student_answer=request.student_answer,
                correct_solution=verification.solutions,
                feedback="La réponse fournie n'est pas exploitable.",
                skill=request.expected_skill,
                error_type="invalid_student_answer",
            )

        expected_values = [self._parse_expression(value) for value in verification.solutions]
        is_correct = self._same_solution_set(student_values, expected_values)

        if is_correct:
            return AssessmentResult(
                status="correct",
                score=100,
                student_answer=request.student_answer,
                correct_solution=verification.solutions,
                feedback="Bonne réponse : la solution est correcte.",
                skill=request.expected_skill,
            )

        return AssessmentResult(
            status="incorrect",
            score=0,
            student_answer=request.student_answer,
            correct_solution=verification.solutions,
            feedback="La réponse est incorrecte. Reprends l'isolement de x.",
            skill=request.expected_skill,
            error_type="wrong_solution",
        )

    @classmethod
    def _split_equation(cls, equation: str) -> tuple[str, str]:
        if equation.count("=") != 1:
            raise ValueError("L'équation doit contenir exactement un signe égal.")

        left, right = (part.strip() for part in equation.split("="))
        if not left or not right:
            raise ValueError("Les deux membres de l'équation sont obligatoires.")
        return left, right

    @classmethod
    def _parse_expression(cls, expression: str):
        return parse_expr(
            expression.replace("×", "*").replace("÷", "/"),
            local_dict={"x": cls._variable},
            transformations=cls._transformations,
        )

    @classmethod
    def _student_values(cls, answer: str) -> list:
        answer = answer.strip()
        if "=" in answer:
            left, right = cls._split_equation(answer)
            if left.replace(" ", "") == "x":
                return [cls._parse_expression(right)]
            if right.replace(" ", "") == "x":
                return [cls._parse_expression(left)]
            raise ValueError("La réponse doit être de la forme x = valeur.")
        return [cls._parse_expression(answer)]

    @staticmethod
    def _same_solution_set(actual: list, expected: list) -> bool:
        if len(actual) != len(expected):
            return False
        return all(any(simplify(value - target) == 0 for target in expected) for value in actual)
