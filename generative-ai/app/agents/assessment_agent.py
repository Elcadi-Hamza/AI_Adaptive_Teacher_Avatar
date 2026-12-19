from __future__ import annotations

import re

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
                skill=request.expected_skill,
                error_type="invalid_equation",
                feedback="L'equation ne peut pas etre evaluee automatiquement.",
            )

        if not request.student_answer.strip():
            return AssessmentResult(
                status="ungradable",
                student_answer=request.student_answer,
                correct_solution=verification.solutions,
                feedback="Aucune reponse n'a ete fournie.",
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
                feedback="La reponse fournie n'est pas exploitable.",
                skill=request.expected_skill,
                error_type="invalid_student_answer",
            )

        expected_values = [self._parse_expression(value) for value in verification.solutions]
        if self._same_solution_set(student_values, expected_values):
            return AssessmentResult(
                status="correct",
                score=100,
                student_answer=request.student_answer,
                correct_solution=verification.solutions,
                feedback="Bonne reponse : la solution est correcte.",
                skill=request.expected_skill,
            )

        error_type = self._classify_incorrect_answer(
            request.equation,
            request.student_answer,
            student_values,
            expected_values,
        )
        return AssessmentResult(
            status="incorrect",
            score=0,
            student_answer=request.student_answer,
            correct_solution=verification.solutions,
            feedback=self._feedback_for_error(error_type),
            skill=request.expected_skill,
            error_type=error_type,
        )

    @classmethod
    def _split_equation(cls, equation: str) -> tuple[str, str]:
        if equation.count("=") != 1:
            raise ValueError("L'equation doit contenir exactement un signe egal.")

        left, right = (part.strip() for part in equation.split("="))
        if not left or not right:
            raise ValueError("Les deux membres de l'equation sont obligatoires.")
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

        # Keep the last x=value assignment from a response containing steps.
        assignments = re.findall(
            r"(?i)\bx\s*=\s*([0-9x+\-*/().^\s]+)",
            answer,
        )
        if assignments:
            return [cls._parse_expression(assignments[-1].strip())]

        if "=" in answer:
            left, right = cls._split_equation(answer)
            if left.replace(" ", "") == "x":
                return [cls._parse_expression(right)]
            if right.replace(" ", "") == "x":
                return [cls._parse_expression(left)]
            raise ValueError("La reponse doit etre de la forme x = valeur.")
        return [cls._parse_expression(answer)]

    @classmethod
    def _classify_incorrect_answer(
        cls,
        equation: str,
        answer: str,
        actual: list,
        expected: list,
    ) -> str:
        """Classify mistakes only when deterministic evidence is available."""

        try:
            left_text, right_text = cls._split_equation(equation)
            left = cls._parse_expression(left_text)
            right = cls._parse_expression(right_text)
            coefficient = simplify(
                left.coeff(cls._variable) - right.coeff(cls._variable)
            )

            if coefficient != 0 and len(actual) == 1 and len(expected) == 1:
                left_constant = left.subs(cls._variable, 0)
                right_constant = right.subs(cls._variable, 0)
                sign_error = simplify(
                    (right_constant + left_constant) / coefficient
                )
                transposition_error = simplify(
                    -((right_constant - left_constant) / coefficient)
                )

                if cls._same_solution_set(actual, [sign_error]):
                    return "sign_error"
                if cls._same_solution_set(actual, [transposition_error]):
                    return "transposition_error"
        except Exception:
            pass

        has_steps = (
            len(re.findall(r"(?i)\bx\s*=", answer)) > 1
            or "\n" in answer
            or "=>" in answer
            or "->" in answer
        )
        if has_steps:
            return "arithmetic_error"
        return "wrong_solution"

    @staticmethod
    def _feedback_for_error(error_type: str) -> str:
        messages = {
            "sign_error": "Le signe a probablement ete inverse pendant la transposition.",
            "transposition_error": "Revois la transposition des termes de l'equation.",
            "arithmetic_error": "La methode est engagee, mais une erreur de calcul apparait dans les etapes.",
            "wrong_solution": "La reponse est incorrecte. Reprends l'isolement de x.",
        }
        return messages[error_type]

    @staticmethod
    def _same_solution_set(actual: list, expected: list) -> bool:
        if len(actual) != len(expected):
            return False
        return all(
            any(simplify(value - target) == 0 for target in expected)
            for value in actual
        )
