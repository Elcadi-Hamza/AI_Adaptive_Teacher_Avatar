"""Mathematical tools for the Assessment Agent (P3).

Public functions (also usable directly by P2's LangGraph tools):
    solve_equation(equation, variable=None)
    verify_step(previous_equation, next_equation, variable=None)
    check_answer(equation, student_answer, variable=None)

Input can be plain text ("2x+6=14") or LaTeX as returned by P1's OCR
("2x^{2}+5x-3=0", "\\frac{x}{2}=3"). No arbitrary code is evaluated: the text
is converted, whitelisted character by character, then parsed by SymPy with a
restricted namespace.
"""
import re
import string

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

MAX_INPUT_LENGTH = 200
MAX_EXPONENT = 20

_LETTERS = {c: sp.Symbol(c) for c in string.ascii_letters}
_LOCAL_DICT = {**_LETTERS, "sqrt": sp.sqrt}
_GLOBAL_DICT = {
    "Integer": sp.Integer,
    "Float": sp.Float,
    "Rational": sp.Rational,
    "Symbol": sp.Symbol,
    "Function": sp.Function,
    # needed by parse_expr(evaluate=False)
    "Add": sp.Add,
    "Mul": sp.Mul,
    "Pow": sp.Pow,
}
_TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
_ALLOWED_CHARS = re.compile(r"^[0-9A-Za-z+\-*/().\s]*$")
_BAD_DOT = re.compile(r"(?<!\d)\.|\.(?!\d)")


class MathError(Exception):
    """Error with a machine-readable type (matches the P2 error_type list)."""

    def __init__(self, error_type: str, message: str):
        super().__init__(message)
        self.error_type = error_type
        self.message = message


# ---------------------------------------------------------------- parsing
_FRAC = re.compile(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
_SQRT = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
_POW = re.compile(r"\^\s*\{([^{}]*)\}")


def to_expression_string(text: str) -> str:
    """Convert LaTeX / unicode math to a plain string SymPy can parse."""
    s = text.strip().strip("$")
    for old, new in {
        "\\left": "", "\\right": "",
        "\\dfrac": "\\frac", "\\tfrac": "\\frac",
        "\\cdot": "*", "\\times": "*", "\\div": "/",
        "−": "-", "–": "-", "×": "*", "·": "*", "÷": "/", "²": "^2", "³": "^3",
    }.items():
        s = s.replace(old, new)

    # Resolve innermost groups first so nesting works
    while True:
        new = _FRAC.sub(r"((\1)/(\2))", s)
        new = _SQRT.sub(r"sqrt(\1)", new)
        new = _POW.sub(r"**(\1)", new)
        if new == s:
            break
        s = new

    s = s.replace("^", "**").replace("{", "(").replace("}", ")")
    s = re.sub(r"(?<=\d),(?=\d)", ".", s)  # French decimal comma
    return s


def parse_expression(text: str) -> sp.Expr:
    if text is None or not text.strip():
        raise MathError("invalid_equation", "Empty expression.")
    if len(text) > MAX_INPUT_LENGTH:
        raise MathError("invalid_equation", "Expression is too long.")

    s = to_expression_string(text)
    if "\\" in s:
        raise MathError("invalid_equation", "Unsupported LaTeX command.")
    if not _ALLOWED_CHARS.match(s) or _BAD_DOT.search(s):
        raise MathError("invalid_equation", "Unsupported character in expression.")

    try:
        expr = parse_expr(
            s,
            local_dict=_LOCAL_DICT,
            global_dict=dict(_GLOBAL_DICT),
            transformations=_TRANSFORMS,
            evaluate=False,
        )
    except Exception:
        raise MathError("invalid_equation", "Could not read this expression.")

    if not isinstance(expr, sp.Basic):
        raise MathError("invalid_equation", "Could not read this expression.")

    # Guard against 9**9**9 style inputs before anything is evaluated
    for p in expr.atoms(sp.Pow):
        e = p.exp
        if not (e.is_Rational and abs(e) <= MAX_EXPONENT):
            raise MathError("invalid_equation", "Unsupported exponent.")

    try:
        # decimals become exact fractions (2.5 -> 5/2) so results stay exact
        return sp.nsimplify(expr.doit(), rational=True)
    except Exception:
        raise MathError("invalid_equation", "Could not evaluate this expression.")


def parse_equation(text: str) -> tuple[sp.Expr, sp.Expr]:
    if text is None or text.count("=") != 1:
        raise MathError("invalid_equation", "An equation needs exactly one '=' sign.")
    left, right = text.split("=")
    return parse_expression(left), parse_expression(right)


def _pick_variable(exprs: list[sp.Expr], variable: str | None) -> sp.Symbol:
    free = set().union(*[e.free_symbols for e in exprs])
    if variable:
        v = sp.Symbol(variable.strip())
        if len(free - {v}) > 0:
            raise MathError("invalid_equation", "Several unknowns: only one is supported.")
        if v not in free:
            raise MathError("invalid_equation", f"Variable '{variable}' is not in the equation.")
        return v
    if not free:
        raise MathError("invalid_equation", "No unknown found in the equation.")
    if len(free) > 1:
        raise MathError(
            "invalid_equation",
            "Several unknowns found: pass `variable` to choose one.",
        )
    return next(iter(free))


# --------------------------------------------------------------- solving
def _real_solutions(expr: sp.Expr, x: sp.Symbol):
    """Return (solution_type, sorted list of exact solutions)."""
    try:
        sol = sp.solveset(expr, x, domain=sp.S.Reals)
    except Exception:
        raise MathError("invalid_equation", "Could not solve this equation.")

    if sol == sp.S.Reals:
        return "all_reals", []
    if sol == sp.S.EmptySet:
        return "no_solution", []
    if isinstance(sol, sp.FiniteSet):
        values = sorted(list(sol), key=lambda v: float(v))
        return "finite", values
    raise MathError("invalid_equation", "This kind of equation is not supported yet.")


def _classify(expr: sp.Expr, x: sp.Symbol) -> tuple[str, int | None]:
    try:
        if expr == 0:
            return "trivial", 0          # e.g. 2x+3 = 2x+3
        d = sp.Poly(sp.together(expr), x).degree()
        if d <= 0:
            return "trivial", 0          # e.g. 2x+3 = 2x+5
        return {1: "linear", 2: "quadratic"}.get(d, "polynomial"), d
    except Exception:
        pass
    return "other", None


def _L(v) -> str:
    return sp.latex(v)


def _paren(v) -> str:
    s = _L(v)
    return f"({s})" if (sp.sympify(v).could_extract_minus_sign()) else s


def _eq(left: str, right: str) -> str:
    return f"{left} = {right}"


def _linear_steps(lhs, rhs, x):
    pl, pr = sp.Poly(lhs, x), sp.Poly(rhs, x)
    a1, b1 = pl.coeff_monomial(x), pl.coeff_monomial(1)
    a2, b2 = pr.coeff_monomial(x), pr.coeff_monomial(1)
    A, C = sp.nsimplify(a1 - a2), sp.nsimplify(b2 - b1)
    xs = _L(x)

    def term(a):
        if a == 1:
            return xs
        if a == -1:
            return f"-{xs}"
        return f"{_L(a)}{xs}"

    steps = [("Voici l'équation à résoudre.", _eq(_L(lhs), _L(rhs)))]
    if A == 0:
        return steps

    if a2 == 0 and b1 != 0:
        if b1 > 0:
            desc = f"Soustrayons {_L(b1)} des deux côtés."
            shown = f"{_L(b2)} - {_L(b1)}"
        else:
            desc = f"Ajoutons {_L(abs(b1))} aux deux côtés."
            shown = f"{_L(b2)} + {_L(abs(b1))}"
        steps.append((desc, _eq(term(a1), shown)))
        if _L(C) != shown:
            steps.append(("Calculons le côté droit.", _eq(term(a1), _L(C))))
    elif a2 != 0 or b1 != 0:
        steps.append((
            f"Regroupons les termes en {xs} d'un côté et les constantes de l'autre.",
            _eq(term(A), _L(C)),
        ))

    if A != 1:
        sol = sp.nsimplify(C / A)
        steps.append((
            f"Divisons les deux côtés par {_L(A)}.",
            _eq(xs, f"\\frac{{{_L(C)}}}{{{_L(A)}}}" if A != -1 else _L(-C)),
        ))
        if _L(sol) != f"\\frac{{{_L(C)}}}{{{_L(A)}}}":
            steps.append(("Simplifions.", _eq(xs, _L(sol))))
    return steps


def _quadratic_steps(lhs, rhs, x):
    expr = sp.expand(lhs - rhs)
    p = sp.Poly(expr, x)
    a, b, c = p.coeff_monomial(x**2), p.coeff_monomial(x), p.coeff_monomial(1)
    xs = _L(x)
    steps = [("Voici l'équation à résoudre.", _eq(_L(lhs), _L(rhs)))]
    standard = _eq(_L(expr), "0")
    if standard != steps[0][1]:
        steps.append(("Mettons l'équation sous la forme ax² + bx + c = 0.", standard))
    delta = sp.nsimplify(b**2 - 4 * a * c)
    steps.append((
        "Calculons le discriminant Δ = b² − 4ac.",
        f"\\Delta = {_paren(b)}^2 - 4 \\cdot {_paren(a)} \\cdot {_paren(c)} = {_L(delta)}",
    ))
    if delta < 0:
        steps.append(("Δ est négatif : il n'y a pas de solution réelle.", "S = \\varnothing"))
    elif delta == 0:
        r = sp.nsimplify(-b / (2 * a))
        steps.append(("Δ = 0 : il y a une solution double.", _eq(xs, _L(r))))
    else:
        r1 = sp.simplify((-b - sp.sqrt(delta)) / (2 * a))
        r2 = sp.simplify((-b + sp.sqrt(delta)) / (2 * a))
        lo, hi = sorted([r1, r2], key=lambda v: float(v))
        steps.append((
            "Δ > 0 : il y a deux solutions, x = (−b ± √Δ) / 2a.",
            f"{xs}_1 = {_L(lo)}, \\quad {xs}_2 = {_L(hi)}",
        ))
    return steps


def solve_equation(equation: str, variable: str | None = None) -> dict:
    lhs, rhs = parse_equation(equation)
    x = _pick_variable([lhs, rhs], variable)
    expr = sp.simplify(lhs - rhs)

    eq_type, degree = _classify(expr, x)
    solution_type, values = _real_solutions(expr, x)

    steps = [("Voici l'équation à résoudre.", _eq(_L(lhs), _L(rhs)))]
    try:
        if eq_type == "linear":
            steps = _linear_steps(lhs, rhs, x)
        elif eq_type == "quadratic":
            steps = _quadratic_steps(lhs, rhs, x)
        elif solution_type == "finite":
            steps.append((
                "Résolvons l'équation.",
                ", \\quad ".join(_eq(_L(x), _L(v)) for v in values),
            ))
    except Exception:
        steps = steps[:1]

    if solution_type == "no_solution":
        steps.append(("L'équation n'a aucune solution réelle.", "S = \\varnothing"))
    elif solution_type == "all_reals":
        steps.append(("Tout réel est solution.", "S = \\mathbb{R}"))

    return {
        "equation": equation,
        "equation_latex": _eq(_L(lhs), _L(rhs)),
        "variable": str(x),
        "equation_type": eq_type,
        "degree": degree,
        "solution_type": solution_type,
        "solutions": [str(v) for v in values],
        "solutions_latex": [_L(v) for v in values],
        "solutions_numeric": [round(float(v), 6) for v in values],
        "steps": [
            {"id": i, "description": d, "latex": l}
            for i, (d, l) in enumerate(steps, start=1)
        ],
    }


# ------------------------------------------------------- verify one step
def verify_step(previous_equation: str, next_equation: str, variable: str | None = None) -> dict:
    """A step is valid when it keeps the same solution set."""
    l1, r1 = parse_equation(previous_equation)
    l2, r2 = parse_equation(next_equation)
    x = _pick_variable([l1, r1, l2, r2], variable)

    t1, s1 = _real_solutions(sp.simplify(l1 - r1), x)
    t2, s2 = _real_solutions(sp.simplify(l2 - r2), x)

    same = t1 == t2 and len(s1) == len(s2) and all(
        sp.simplify(a - b) == 0 for a, b in zip(s1, s2)
    )

    error_type = None
    message = "Étape valide : les deux équations ont les mêmes solutions."
    if not same:
        error_type = "invalid_step"
        message = "Étape invalide : les solutions ne sont plus les mêmes."
        if (
            t1 == t2 == "finite"
            and len(s1) == len(s2)
            and all(sp.simplify(a + b) == 0 for a, b in zip(s1, reversed(s2)))
        ):
            error_type = "sign_error"
            message = "Étape invalide : probable erreur de signe."

    return {
        "valid": same,
        "error_type": error_type,
        "message": message,
        "previous_solutions": [str(v) for v in s1],
        "next_solutions": [str(v) for v in s2],
    }


# ---------------------------------------------------------- check answer
_NO_SOLUTION = re.compile(r"aucune|pas de solution|no solution|∅|\\emptyset|\\varnothing", re.I)
_ALL_REALS = re.compile(r"tout r[ée]el|tous les r[ée]els|all reals|\\mathbb\{?R\}?|^\s*R\s*$", re.I)
_SPLIT = re.compile(r"\s*(?:;|\bou\b|\bor\b|\bet\b|\band\b|,\s+)\s*", re.I)
_LHS_VAR = re.compile(r"^[A-Za-z](?:_?\{?\d+\}?)?$")


def _parse_student_values(text: str) -> list[sp.Expr]:
    t = (text or "").strip()
    if not t:
        raise MathError("empty_answer", "No answer was given.")

    t = t.replace("\\{", "").replace("\\}", "").strip()
    if t.startswith("{") and t.endswith("}"):
        t = t[1:-1]

    values = []
    for part in _SPLIT.split(t):
        part = part.strip().rstrip(".")
        if not part:
            continue
        if "=" in part:
            if part.count("=") != 1:
                raise MathError("invalid_student_answer", "Could not read the answer.")
            lhs, part = (s.strip() for s in part.split("="))
            if not _LHS_VAR.match(lhs):
                raise MathError("invalid_student_answer", "Could not read the answer.")
        try:
            value = parse_expression(part)
        except MathError:
            raise MathError("invalid_student_answer", "Could not read the answer.")
        if value.free_symbols:
            raise MathError("invalid_student_answer", "The answer must be a number.")
        values.append(sp.nsimplify(value))

    if not values:
        raise MathError("empty_answer", "No answer was given.")
    return values


def _same_value(a, b) -> bool:
    return sp.simplify(a - b) == 0


def check_answer(equation: str, student_answer: str, variable: str | None = None) -> dict:
    """Compare a student's answer with the verified solution.

    score: 100 correct, 0 incorrect, None when the answer could not be
    evaluated (empty / unreadable), as defined in the P2 contract.
    """
    solved = solve_equation(equation, variable)
    expected_type = solved["solution_type"]
    expected = [sp.sympify(s) for s in solved["solutions"]]

    def result(correct, score, error_type, feedback, student_values=None):
        return {
            "correct": correct,
            "score": score,
            "error_type": error_type,
            "feedback": feedback,
            "expected_solutions": solved["solutions"],
            "solution_type": expected_type,
            "student_values": [str(v) for v in (student_values or [])],
        }

    text = (student_answer or "").strip()
    if not text:
        return result(False, None, "empty_answer", "Aucune réponse n'a été donnée.")

    # "no solution" / "all reals" answers
    if _NO_SOLUTION.search(text):
        ok = expected_type == "no_solution"
        return result(ok, 100.0 if ok else 0.0, None if ok else "wrong_solution",
                      "Correct." if ok else "Cette équation a une autre solution.")
    if _ALL_REALS.search(text):
        ok = expected_type == "all_reals"
        return result(ok, 100.0 if ok else 0.0, None if ok else "wrong_solution",
                      "Correct." if ok else "Cette équation a une autre solution.")

    try:
        values = _parse_student_values(text)
    except MathError as e:
        return result(False, None, e.error_type, "La réponse n'a pas pu être lue.")

    if expected_type != "finite":
        return result(False, 0.0, "wrong_solution",
                      "Cette équation n'a pas de solution isolée.", values)

    matched = [e for e in expected if any(_same_value(e, v) for v in values)]
    extra = [v for v in values if not any(_same_value(e, v) for e in expected)]

    if len(matched) == len(expected) and not extra:
        return result(True, 100.0, None, "Bravo, la réponse est correcte.", values)

    error_type = "wrong_solution"
    feedback = "La réponse est incorrecte."

    if matched and not extra:
        error_type = "incomplete_solution"
        feedback = "Il manque au moins une solution."
    elif len(expected) == 1 and len(values) == 1:
        e, v = expected[0], values[0]
        if e != 0 and _same_value(e, -v):
            error_type = "sign_error"
            feedback = "Attention au signe de la solution."
        elif solved["equation_type"] == "linear":
            lhs, rhs = parse_equation(equation)
            x = sp.Symbol(solved["variable"])
            pl, pr = sp.Poly(lhs, x), sp.Poly(rhs, x)
            a1, b1 = pl.coeff_monomial(x), pl.coeff_monomial(1)
            a2, b2 = pr.coeff_monomial(x), pr.coeff_monomial(1)
            if a2 == 0 and a1 != 0 and b1 != 0 and _same_value((b2 + b1) / a1, v):
                error_type = "transposition_error"
                feedback = "Quand on déplace un terme de l'autre côté, son signe change."

    return result(False, 0.0, error_type, feedback, values)
