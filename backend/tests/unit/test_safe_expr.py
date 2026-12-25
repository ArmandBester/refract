from __future__ import annotations

import math

import numpy as np
import pytest

from app.fitting.safe_expr import (
    MAX_AST_DEPTH,
    MAX_AST_NODES,
    MAX_EXPRESSION_LENGTH,
    MAX_PARAMETERS,
    SafeExpressionError,
    compile_expression,
)


def _eval(expression: str, parameters: list[str], xs, values: dict[str, float] | None = None):
    evaluator = compile_expression(expression, parameters)
    return evaluator(np.asarray(xs, dtype=float), values or {})


def test_basic_operators_and_precedence() -> None:
    xs = np.array([1.0, 2.0, 3.0])
    result = _eval("a + b * X ** 2 - c / X", ["a", "b", "c"], xs, {"a": 1.0, "b": 2.0, "c": 3.0})
    assert np.allclose(result, 1.0 + 2.0 * xs**2 - 3.0 / xs)
    unary = _eval("-a * X + +b", ["a", "b"], xs, {"a": 2.0, "b": 5.0})
    assert np.allclose(unary, -2.0 * xs + 5.0)


def test_allowed_functions_and_constant() -> None:
    xs = np.array([0.25, 0.5, 1.0])
    funcs = {
        "exp": np.exp,
        "log": np.log,
        "log10": np.log10,
        "sqrt": np.sqrt,
        "abs": np.abs,
        "sin": np.sin,
        "cos": np.cos,
        "tan": np.tan,
        "arcsin": np.arcsin,
        "arccos": np.arccos,
        "arctan": np.arctan,
        "sinh": np.sinh,
        "cosh": np.cosh,
        "tanh": np.tanh,
    }
    for name, numpy_fn in funcs.items():
        result = _eval(f"{name}(X)", [], xs)
        assert np.allclose(result, numpy_fn(xs)), name
    pi_value = _eval("pi * X", [], xs)
    assert np.allclose(pi_value, math.pi * xs)


def test_scalar_expression_broadcasts_to_x_shape() -> None:
    result = _eval("a", ["a"], [1.0, 2.0, 3.0], {"a": 4.0})
    assert result.shape == (3,)
    assert np.allclose(result, [4.0, 4.0, 4.0])


@pytest.mark.parametrize(
    "expression",
    [
        "",
        "   ",
        "a + * X",
        "1 +",
        "a.real",
        "X[0]",
        "lambda X: X",
        "[a, b]",
        "{'a': 1}",
        "'text'",
        "a < b",
        "a and b",
        "a if b else c",
        "__import__('os').system('echo bad')",
        "(1).__class__",
        "gamma(X)",
        "exp(x=X)",
        "exp()",
        "exp(X, X)",
        "max(X, a)",
        "True",
        "None",
        "1e309",
        "X if X > 0 else a",
    ],
)
def test_rejected_syntax(expression: str) -> None:
    with pytest.raises(SafeExpressionError):
        compile_expression(expression, ["a", "b", "c"])


def test_limits_and_names() -> None:
    with pytest.raises(SafeExpressionError):
        compile_expression("a" * (MAX_EXPRESSION_LENGTH + 1), ["a"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + " + "+".join(["X"] * (MAX_AST_NODES + 5)), ["a"])
    deep = "-" * (MAX_AST_DEPTH + 2) + "X"
    with pytest.raises(SafeExpressionError):
        compile_expression(deep, [])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a" * 33])
    too_many = [f"p{i}" for i in range(MAX_PARAMETERS + 1)]
    with pytest.raises(SafeExpressionError):
        compile_expression(" + ".join(too_many), too_many)
    with pytest.raises(SafeExpressionError):
        compile_expression("a + b", ["a", "a"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + 1", [])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + b", ["a"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a", "X"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a", "pi"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a", "exp"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a", "1bad"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a", "b-c"])
    with pytest.raises(SafeExpressionError):
        compile_expression("unknown + X", ["a"])
    with pytest.raises(SafeExpressionError):
        compile_expression("a + X", ["a", "b"])


def test_non_finite_evaluation_is_returned_for_fit_checks() -> None:
    result = _eval("sqrt(X)", [], [-1.0, 4.0])
    assert np.isnan(result[0])
    assert result[1] == 2.0
    with np.errstate(all="ignore"):
        overflow = _eval("exp(X)", [], [1000.0])
    assert np.isfinite(overflow).all()
