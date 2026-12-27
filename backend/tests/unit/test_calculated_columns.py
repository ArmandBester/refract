from __future__ import annotations

import numpy as np
import pytest

from app.fitting.safe_expr import SafeExpressionError, compile_formula
from app.services.calculated_columns import (
    CalculatedColumnError,
    apply_calculated_columns,
    normalize_formula,
)


def _columns(*specs: tuple[str, str | None]) -> list[dict[str, object]]:
    return [
        {
            "title": title,
            "role": "value",
            "group": None,
            **({"formula": formula} if formula is not None else {}),
        }
        for title, formula in specs
    ]


def test_normalize_formula_strips_optional_equals() -> None:
    assert normalize_formula(" = [A] + 1 ") == "[A] + 1"
    assert normalize_formula("[A] * 2") == "[A] * 2"
    with pytest.raises(CalculatedColumnError, match="cannot be empty"):
        normalize_formula("  =  ")


def test_formula_compiles_references_and_rejects_unknown_or_x() -> None:
    columns = ["Column 1", "Dose"]
    refs, evaluate = compile_formula("[Column 1] * 2 + [Dose] ** 2", columns)
    assert refs == (0, 1)
    values = np.array([[1.0, 3.0], [2.0, 4.0]])
    assert np.allclose(evaluate(values), [1 * 2 + 9, 2 * 2 + 16])

    refs_only, evaluate_only = compile_formula("[Dose] / 2", columns)
    assert refs_only == (1,)
    assert np.allclose(evaluate_only(np.array([[1.0, 6.0]])), [3.0])

    with pytest.raises(SafeExpressionError, match="unknown column"):
        compile_formula("[Missing] + 1", columns)
    with pytest.raises(SafeExpressionError, match="more than one column"):
        compile_formula("[A] + 1", ["A", "A"])
    with pytest.raises(SafeExpressionError, match="not closed"):
        compile_formula("[A + 1", columns)
    with pytest.raises(SafeExpressionError, match="Unexpected closing bracket"):
        compile_formula("A] + 1", columns)
    with pytest.raises(SafeExpressionError, match="cannot be empty"):
        compile_formula("[] + 1", columns)
    with pytest.raises(SafeExpressionError, match="not available in column formulas"):
        compile_formula("X + 1", columns)
    with pytest.raises(SafeExpressionError, match="Unknown name"):
        compile_formula("_formula_0 + [Column 1]", columns)
    with pytest.raises(SafeExpressionError):
        compile_formula("__import__('os').system('echo bad')", columns)
    with pytest.raises(SafeExpressionError):
        compile_formula("gamma([Column 1])", columns)


def test_apply_calculated_columns_handles_dependencies_and_missing_rows() -> None:
    columns = _columns(
        ("A", None),
        ("B", None),
        ("Sum", "[A] + [B]"),
        ("Double", "[Sum] * 2"),
    )
    rows = [["2", "3", None, None], ["4", None, None, None], ["text", "5", None, None]]
    result = apply_calculated_columns("multiple_variables", columns, rows)
    assert result == [
        ["2", "3", "5", "10"],
        ["4", None, None, None],
        ["text", "5", None, None],
    ]


def test_apply_calculated_columns_uses_functions_and_blank_on_errors() -> None:
    columns = _columns(
        ("A", None),
        ("B", None),
        ("Calc", "sqrt([A]) + log([B])"),
        ("Ratio", "[A] / [B]"),
    )
    rows = [["4", "1", None, None], ["4", "0", None, None], ["-1", "1", None, None]]
    result = apply_calculated_columns("multiple_variables", columns, rows)
    assert result[0] == ["4", "1", "2", "4"]
    assert result[1] == ["4", "0", None, None]
    assert result[2] == ["-1", "1", None, "-1"]


def test_apply_calculated_columns_formats_numbers_and_ignores_old_values() -> None:
    columns = _columns(("A", None), ("Third", "[A] / 3"), ("Constant", "2 + 3"))
    rows = [["1", "999", "old"], ["3", "999", "old"]]
    result = apply_calculated_columns("multiple_variables", columns, rows)
    assert result == [["1", "0.333333333333", "5"], ["3", "1", "5"]]


def test_apply_calculated_columns_supports_forward_references() -> None:
    columns = _columns(("First", "[Second] + 1"), ("Second", "[A] * 2"), ("A", None))
    rows = [[None, None, "2"]]
    result = apply_calculated_columns("multiple_variables", columns, rows)
    assert result == [["5", "4", "2"]]


def test_apply_calculated_columns_rejects_cycles_and_non_multiple_variables() -> None:
    direct = _columns(("A", "[A] + 1"))
    with pytest.raises(CalculatedColumnError, match="cycle"):
        apply_calculated_columns("multiple_variables", direct, [["1"]])

    indirect = _columns(("A", "[B] + 1"), ("B", "[A] + 1"))
    with pytest.raises(CalculatedColumnError, match="cycle"):
        apply_calculated_columns("multiple_variables", indirect, [["1", "2"]])

    formula_columns = _columns(("A", None), ("Calc", "[A] * 2"))
    with pytest.raises(CalculatedColumnError, match="Multiple variables"):
        apply_calculated_columns("column", formula_columns, [["1", "2"]])


def test_apply_calculated_columns_rejects_bad_formula_and_missing_reference() -> None:
    bad = _columns(("A", None), ("Calc", "exp([A]"))
    with pytest.raises(CalculatedColumnError, match="Formula"):
        apply_calculated_columns("multiple_variables", bad, [["1", "2"]])

    missing = _columns(("A", None), ("Calc", "[Missing] * 2"))
    with pytest.raises(CalculatedColumnError, match="Formula"):
        apply_calculated_columns("multiple_variables", missing, [["1", "2"]])
