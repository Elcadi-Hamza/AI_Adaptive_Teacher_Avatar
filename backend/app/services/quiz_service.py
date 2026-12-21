"""Quiz Engine: deterministic exercise generation (no LLM needed).

Every generated equation is checked with math_service, so the exercise is
guaranteed to be parseable and to have finite real solutions.
"""
import random
import unicodedata
from math import lcm

from app.services import math_service

DEFAULT_TOPIC = "equations du premier degré"


class QuizError(Exception):
    def __init__(self, error_type: str, message: str):
        super().__init__(message)
        self.error_type = error_type
        self.message = message


# ------------------------------------------------------------- formatting
def _sgn(n: int) -> str:
    return f" + {n}" if n > 0 else f" - {-n}"


def _coef(a: int) -> str:
    if a == 1:
        return "x"
    if a == -1:
        return "-x"
    return f"{a}x"


def _poly(a: int, b: int, c: int) -> str:
    parts = []
    for coef, name in ((a, "x^2"), (b, "x"), (c, "")):
        if coef == 0:
            continue
        mag = abs(coef)
        body = (("" if mag == 1 else str(mag)) + name) if name else str(mag)
        if not parts:
            parts.append(("-" if coef < 0 else "") + body)
        else:
            parts.append(f" {'-' if coef < 0 else '+'} {body}")
    return "".join(parts)


def _nz(r: random.Random, lo: int, hi: int) -> int:
    return r.choice([v for v in range(lo, hi + 1) if v != 0])


# ------------------------------------------------------------- generators
def g_one_step(r):
    x = _nz(r, -9, 12)
    if r.random() < 0.5:
        b = _nz(r, -15, 15)
        return f"x{_sgn(b)} = {x + b}"
    a = r.randint(2, 9)
    return f"{a}x = {a * x}"


def g_isolate(r):
    a, x, b = r.randint(2, 9), _nz(r, -8, 12), _nz(r, -12, 12)
    return f"{a}x{_sgn(b)} = {a * x + b}"


def g_both_sides(r):
    a = r.randint(2, 9)
    c = r.choice([v for v in range(1, 10) if v != a])
    x, b = _nz(r, -8, 10), _nz(r, -10, 10)
    d = a * x + b - c * x
    right = _coef(c) + (_sgn(d) if d else "")
    return f"{_coef(a)}{_sgn(b)} = {right}"


def g_distribute(r):
    a, x, b = r.randint(2, 7), _nz(r, -8, 10), _nz(r, -9, 9)
    return f"{a}(x{_sgn(b)}) = {a * (x + b)}"


def g_fraction(r):
    a, k, b = r.randint(2, 6), _nz(r, -6, 8), _nz(r, -9, 9)
    return f"x/{a}{_sgn(b)} = {k + b}"


def g_fractions_both(r):
    a, c = r.sample(range(2, 7), 2)
    x, b = lcm(a, c) * _nz(r, -3, 4), _nz(r, -9, 9)
    d = x // a + b - x // c
    return f"x/{a}{_sgn(b)} = x/{c}" + (_sgn(d) if d else "")


def g_distribute_both(r):
    a, c = r.sample(range(2, 7), 2)
    x, b, d = _nz(r, -6, 8), _nz(r, -6, 6), _nz(r, -6, 6)
    e = a * (x + b) - c * (x + d)
    return f"{a}(x{_sgn(b)}) = {c}(x{_sgn(d)})" + (_sgn(e) if e else "")


def g_square_root(r):
    k = r.randint(2, 12)
    if r.random() < 0.5:
        return f"x^2 = {k * k}"
    return f"x^2 - {k * k} = 0"


def g_factorable(r):
    r1, r2 = r.randint(-7, 7), r.randint(-7, 7)
    if r1 == 0 and r2 == 0:
        r2 = 3
    return f"{_poly(1, -(r1 + r2), r1 * r2)} = 0"


def g_quadratic_formula(r):
    while True:
        m1, m2 = r.randint(1, 3), r.randint(1, 3)
        if m1 * m2 > 1:
            break
    n1, n2 = _nz(r, -6, 6), _nz(r, -6, 6)
    # (m1 x - n1)(m2 x - n2) = 0
    return f"{_poly(m1 * m2, -(m1 * n2 + m2 * n1), n1 * n2)} = 0"


REGISTRY = {
    ("linear", "beginner"): [
        ("one_step_equation", g_one_step),
        ("isolate_variable", g_isolate),
    ],
    ("linear", "intermediate"): [
        ("variables_both_sides", g_both_sides),
        ("distribute_and_solve", g_distribute),
        ("fraction_equation", g_fraction),
    ],
    ("linear", "advanced"): [
        ("fractions_both_sides", g_fractions_both),
        ("distribute_both_sides", g_distribute_both),
    ],
    ("quadratic", "beginner"): [("square_root_equation", g_square_root)],
    ("quadratic", "intermediate"): [("factorable_quadratic", g_factorable)],
    ("quadratic", "advanced"): [("quadratic_formula", g_quadratic_formula)],
}


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def topic_family(topic: str) -> str | None:
    n = _norm(topic)
    if any(k in n for k in ("second", "quadr", "2nd")):
        return "quadratic"
    if any(k in n for k in ("premier", "1er", "lineaire", "linear", "first")):
        return "linear"
    return None


def generate_questions(
    topic: str,
    difficulty: str,
    n: int,
    avoid: set[str] | None = None,
    seed: int | None = None,
) -> list[dict]:
    family = topic_family(topic)
    if family is None:
        raise QuizError(
            "unsupported_topic",
            "Supported topics: 'equations du premier degré', "
            "'equations du second degré'.",
        )

    rng = random.Random(seed)
    generators = list(REGISTRY[(family, difficulty)])
    rng.shuffle(generators)

    avoid = {a.replace(" ", "") for a in (avoid or set())}
    in_quiz: set[str] = set()
    out = []

    for i in range(n):
        skill, fn = generators[i % len(generators)]
        chosen = None

        # first try to avoid recent exercises, then only avoid duplicates
        for blocked in (avoid | in_quiz, in_quiz):
            for _ in range(40):
                equation = fn(rng)
                if equation.replace(" ", "") in blocked:
                    continue
                solved = math_service.solve_equation(equation)
                if solved["solution_type"] != "finite":
                    continue
                chosen = (equation, solved["equation_latex"])
                break
            if chosen:
                break

        if chosen is None:
            raise QuizError("generation_failed", "Could not generate a new exercise.")

        in_quiz.add(chosen[0].replace(" ", ""))
        out.append({
            "equation": chosen[0],
            "equation_latex": chosen[1],
            "skill": skill,
        })
    return out


# --------------------------------------------------------------- mastery
def mastery_from_scores(scores: list[float | None]) -> str:
    """Simple deterministic mapping, used only when P3 records progress."""
    valid = [s for s in scores if s is not None]
    if not valid:
        return "unknown"
    avg = sum(valid) / len(valid)
    if avg >= 90 and len(valid) >= 5:
        return "mastered"
    if avg >= 75:
        return "advanced"
    if avg >= 55:
        return "intermediate"
    if avg >= 35:
        return "developing"
    return "beginner"