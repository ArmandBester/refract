"""Safe AST-whitelist expression evaluator for user-defined curve equations.

Expressions are parsed with ``ast.parse(..., mode="eval")`` and interpreted
directly. No ``eval`` or ``exec`` is used. Only numeric constants, X, declared
parameter names, ``pi``, arithmetic operators, and a small list of one-argument
functions are accepted.
"""

from __future__ import annotations

import ast
import math
import operator
import re
from collections.abc import Callable, Sequence
from typing import Any, cast

import numpy as np

MAX_EXPRESSION_LENGTH = 500
MAX_AST_NODES = 100
MAX_AST_DEPTH = 20
MAX_PARAMETERS = 8
MAX_PARAMETER_NAME_LENGTH = 32

NAME_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

Evaluator = Callable[[np.ndarray, dict[str, float]], np.ndarray]
FormulaEvaluator = Callable[[np.ndarray], np.ndarray]
Value = float | np.ndarray
NodeFunction = Callable[[dict[str, Value]], Value]


class SafeExpressionError(ValueError):
    """Raised when an expression or parameter list is not allowed."""


def _clipped_exp(values: Value) -> Value:
    return cast(Value, np.exp(np.clip(values, -700.0, 700.0)))


def _numpy_function(name: str) -> Callable[[Value], Value]:
    function: Any = getattr(np, name)

    def apply(values: Value) -> Value:
        return cast(Value, function(values))

    return apply


ALLOWED_FUNCTIONS: dict[str, Callable[[Value], Value]] = {
    "exp": _clipped_exp,
    "log": _numpy_function("log"),
    "log10": _numpy_function("log10"),
    "sqrt": _numpy_function("sqrt"),
    "abs": _numpy_function("abs"),
    "sin": _numpy_function("sin"),
    "cos": _numpy_function("cos"),
    "tan": _numpy_function("tan"),
    "arcsin": _numpy_function("arcsin"),
    "arccos": _numpy_function("arccos"),
    "arctan": _numpy_function("arctan"),
    "sinh": _numpy_function("sinh"),
    "cosh": _numpy_function("cosh"),
    "tanh": _numpy_function("tanh"),
}

RESERVED_NAMES = frozenset({"X", "pi", *ALLOWED_FUNCTIONS})


def _binary(operation: Callable[[Any, Any], Any]) -> Callable[[Value, Value], Value]:
    def apply(left: Value, right: Value) -> Value:
        return cast(Value, operation(left, right))

    return apply


_BINARY_OPERATORS: dict[type[ast.operator], Callable[[Value, Value], Value]] = {
    ast.Add: _binary(operator.add),
    ast.Sub: _binary(operator.sub),
    ast.Mult: _binary(operator.mul),
    ast.Div: _binary(operator.truediv),
    ast.Pow: _binary(operator.pow),
}


def validate_parameter_names(parameters: Sequence[str]) -> tuple[str, ...]:
    """Validate parameter names and return them as a tuple."""
    names = list(parameters)
    if len(names) > MAX_PARAMETERS:
        raise SafeExpressionError(
            f"At most {MAX_PARAMETERS} parameters are allowed; got {len(names)}."
        )
    seen: set[str] = set()
    for name in names:
        if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
            raise SafeExpressionError(f"Invalid parameter name: {name!r}.")
        if len(name) > MAX_PARAMETER_NAME_LENGTH:
            raise SafeExpressionError(
                f"Parameter name is longer than {MAX_PARAMETER_NAME_LENGTH} characters: {name!r}."
            )
        if name in RESERVED_NAMES:
            raise SafeExpressionError(f"Parameter name is reserved: {name!r}.")
        if name in seen:
            raise SafeExpressionError(f"Duplicate parameter name: {name!r}.")
        seen.add(name)
    return tuple(names)


def _validate_tree(
    node: ast.AST,
    allowed_names: set[str],
    depth: int,
    counter: list[int],
    *,
    allow_x: bool = True,
) -> set[str]:
    depth += 1
    if depth > MAX_AST_DEPTH:
        raise SafeExpressionError(f"Expression is nested deeper than {MAX_AST_DEPTH} levels.")
    counter[0] += 1
    if counter[0] > MAX_AST_NODES:
        raise SafeExpressionError(f"Expression has more than {MAX_AST_NODES} syntax nodes.")
    used: set[str] = set()
    if isinstance(node, ast.Expression):
        return _validate_tree(node.body, allowed_names, depth, counter, allow_x=allow_x)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise SafeExpressionError("Only numeric constants are allowed.")
        if not math.isfinite(float(node.value)):
            raise SafeExpressionError("Numeric constants must be finite.")
        return used
    if isinstance(node, ast.Name):
        if node.id == "pi":
            return used
        if node.id == "X":
            if not allow_x:
                raise SafeExpressionError("X is not available in column formulas.")
            return used
        if node.id not in allowed_names:
            raise SafeExpressionError(f"Unknown name in expression: {node.id!r}.")
        used.add(node.id)
        return used
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, (ast.UAdd, ast.USub)):
            raise SafeExpressionError("Only unary + and - are allowed.")
        return _validate_tree(node.operand, allowed_names, depth, counter, allow_x=allow_x)
    if isinstance(node, ast.BinOp):
        if type(node.op) not in _BINARY_OPERATORS:
            raise SafeExpressionError("Only +, -, *, /, and ** operators are allowed.")
        used |= _validate_tree(node.left, allowed_names, depth, counter, allow_x=allow_x)
        used |= _validate_tree(node.right, allowed_names, depth, counter, allow_x=allow_x)
        return used
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise SafeExpressionError("Only direct calls to allowed function names are allowed.")
        if node.func.id not in ALLOWED_FUNCTIONS:
            raise SafeExpressionError(f"Unknown function: {node.func.id!r}.")
        if node.keywords:
            raise SafeExpressionError("Function keyword arguments are not allowed.")
        if len(node.args) != 1:
            raise SafeExpressionError(f"Function {node.func.id!r} requires exactly one argument.")
        if any(isinstance(argument, ast.Starred) for argument in node.args):
            raise SafeExpressionError("Starred arguments are not allowed.")
        return _validate_tree(node.args[0], allowed_names, depth, counter, allow_x=allow_x)
    raise SafeExpressionError(f"Syntax is not allowed: {type(node).__name__}.")


def parse_expression(expression: str, parameters: Sequence[str]) -> ast.Expression:
    """Validate and parse one expression for the given parameter names."""
    names = validate_parameter_names(parameters)
    if not isinstance(expression, str):
        raise SafeExpressionError("Expression must be a string.")
    cleaned = expression.strip()
    if not cleaned:
        raise SafeExpressionError("Expression must not be empty.")
    if len(cleaned) > MAX_EXPRESSION_LENGTH:
        raise SafeExpressionError(f"Expression is longer than {MAX_EXPRESSION_LENGTH} characters.")
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as error:
        raise SafeExpressionError(f"Expression could not be parsed: {error.msg}.") from error
    counter = [0]
    used = _validate_tree(tree, set(names), 0, counter)
    unused = [name for name in names if name not in used]
    if unused:
        raise SafeExpressionError(
            "Every parameter must appear in the expression; unused: " + ", ".join(unused) + "."
        )
    return tree


def _compile_node(node: ast.AST) -> NodeFunction:
    if isinstance(node, ast.Expression):
        return _compile_node(node.body)
    if isinstance(node, ast.Constant):
        value = float(cast(int | float, node.value))
        return lambda env: value
    if isinstance(node, ast.Name):
        if node.id == "pi":
            return lambda env: math.pi
        name = node.id
        return lambda env: env[name]
    if isinstance(node, ast.UnaryOp):
        operand = _compile_node(node.operand)
        if isinstance(node.op, ast.USub):
            return lambda env: -operand(env)
        return operand
    if isinstance(node, ast.BinOp):
        left = _compile_node(node.left)
        right = _compile_node(node.right)
        operation = _BINARY_OPERATORS[type(node.op)]
        return lambda env: operation(left(env), right(env))
    if isinstance(node, ast.Call):
        assert isinstance(node.func, ast.Name)
        function = ALLOWED_FUNCTIONS[node.func.id]
        argument = _compile_node(node.args[0])
        return lambda env: function(argument(env))
    raise SafeExpressionError(f"Syntax is not allowed: {type(node).__name__}.")


_cache: dict[tuple[str, tuple[str, ...]], Evaluator] = {}


def compile_expression(expression: str, parameters: Sequence[str]) -> Evaluator:
    """Return a vectorized evaluator for a validated expression."""
    tree = parse_expression(expression, parameters)
    cache_key = (expression.strip(), tuple(parameters))
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached
    compiled = _compile_node(tree)
    concrete = tuple(parameters)

    def evaluate(xs: np.ndarray, values: dict[str, float]) -> np.ndarray:
        array = np.asarray(xs, dtype=float)
        env: dict[str, Value] = {"X": array}
        for name in concrete:
            if name not in values:
                raise SafeExpressionError(f"Missing value for parameter: {name!r}.")
            env[name] = float(values[name])
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            result = compiled(env)
            broadcast = np.broadcast_to(np.asarray(result, dtype=float), array.shape)
            return np.asarray(broadcast, dtype=float)

    _cache[cache_key] = evaluate
    return evaluate


def _rewrite_formula(
    expression: str, column_titles: Sequence[str]
) -> tuple[str, tuple[int, ...], str]:
    title_indices: dict[str, list[int]] = {}
    for index, title in enumerate(column_titles):
        title_indices.setdefault(title.strip(), []).append(index)
    prefix = "_formula_"
    while re.search(rf"(?<![A-Za-z0-9_]){re.escape(prefix)}[0-9]+(?![A-Za-z0-9_])", expression):
        prefix += "_"
    parts: list[str] = []
    references: list[int] = []
    names: dict[int, str] = {}
    cursor = 0
    while cursor < len(expression):
        character = expression[cursor]
        if character == "]":
            raise SafeExpressionError("Unexpected closing bracket in column formula.")
        if character != "[":
            parts.append(character)
            cursor += 1
            continue
        end = expression.find("]", cursor + 1)
        if end == -1:
            raise SafeExpressionError("Column reference is not closed.")
        title = expression[cursor + 1 : end].strip()
        if not title:
            raise SafeExpressionError("Column reference cannot be empty.")
        if "[" in title:
            raise SafeExpressionError("Column reference cannot contain '['.")
        indices = title_indices.get(title)
        if not indices:
            raise SafeExpressionError(f"Formula refers to unknown column: {title!r}.")
        if len(indices) > 1:
            raise SafeExpressionError(f"Column reference {title!r} matches more than one column.")
        index = indices[0]
        if index not in names:
            names[index] = f"{prefix}{len(names)}"
            references.append(index)
        parts.append(f"({names[index]})")
        cursor = end + 1
    return "".join(parts), tuple(references), prefix


def compile_formula(
    expression: str, column_titles: Sequence[str]
) -> tuple[tuple[int, ...], FormulaEvaluator]:
    """Compile a column formula that references columns as ``[Title]``."""
    if not isinstance(expression, str):
        raise SafeExpressionError("Expression must be a string.")
    raw = expression.strip()
    if not raw:
        raise SafeExpressionError("Expression must not be empty.")
    if len(raw) > MAX_EXPRESSION_LENGTH:
        raise SafeExpressionError(f"Expression is longer than {MAX_EXPRESSION_LENGTH} characters.")
    rewritten, references, prefix = _rewrite_formula(raw, column_titles)
    try:
        tree = ast.parse(rewritten, mode="eval")
    except SyntaxError as error:
        raise SafeExpressionError(f"Expression could not be parsed: {error.msg}.") from error
    allowed_names = {f"{prefix}{index}" for index in range(len(references))}
    _validate_tree(tree, allowed_names, 0, [0], allow_x=False)
    compiled = _compile_node(tree)
    title_count = len(column_titles)

    def evaluate(values: np.ndarray) -> np.ndarray:
        matrix = np.asarray(values, dtype=float)
        if matrix.ndim != 2 or matrix.shape[1] != title_count:
            raise SafeExpressionError(
                "Formula input must be a 2D array with one column per table column."
            )
        row_count = matrix.shape[0]
        env: dict[str, Value] = {
            f"{prefix}{position}": matrix[:, column_index]
            for position, column_index in enumerate(references)
        }
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            result = compiled(env)
            broadcast = np.broadcast_to(np.asarray(result, dtype=float), (row_count,))
            return np.array(broadcast, dtype=float)

    return references, evaluate


__all__ = [
    "ALLOWED_FUNCTIONS",
    "MAX_AST_DEPTH",
    "MAX_AST_NODES",
    "MAX_EXPRESSION_LENGTH",
    "MAX_PARAMETERS",
    "RESERVED_NAMES",
    "SafeExpressionError",
    "compile_expression",
    "compile_formula",
    "parse_expression",
    "validate_parameter_names",
]
