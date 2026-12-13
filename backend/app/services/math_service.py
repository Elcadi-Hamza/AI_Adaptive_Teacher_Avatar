import sympy as sp

def solve_equation(equation: str):
    x = sp.Symbol("x")

    left, right = equation.split("=")

    expr = sp.sympify(left) - sp.sympify(right)

    solutions = sp.solve(expr, x)

    return {
        "equation": equation,
        "solutions": [str(s) for s in solutions]
    }