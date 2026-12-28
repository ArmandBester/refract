from __future__ import annotations

import numpy as np
import pytest

from app.stats.stable_linear_algebra import svd_inverse, svd_solve


def test_svd_inverse_and_solve_match_numpy_on_well_conditioned_inputs() -> None:
    matrix = np.array([[4.0, 1.0], [1.0, 3.0]])
    rhs = np.array([1.0, 2.0])
    inverse = svd_inverse(matrix)
    solution = svd_solve(matrix, rhs)
    assert inverse is not None
    assert solution is not None
    np.testing.assert_allclose(inverse @ matrix, np.eye(2), rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(solution, np.linalg.solve(matrix, rhs), rtol=1e-12)


def test_svd_inverse_and_solve_reject_rank_deficient_and_non_finite_inputs() -> None:
    singular = np.array([[1.0, 2.0], [2.0, 4.0]])
    assert svd_inverse(singular) is None
    assert svd_solve(singular, np.array([1.0, 2.0])) is None
    assert svd_inverse(np.array([[np.nan, 0.0], [0.0, 1.0]])) is None
    assert svd_solve(np.eye(2), np.array([np.inf, 1.0])) is None
    assert svd_inverse(np.zeros((2, 3))) is None


def test_svd_inverse_rank_tolerance_boundary() -> None:
    tolerance = 2 * float(np.finfo(float).eps)
    matrix = np.zeros((2, 2), dtype=float)
    matrix[0, 0] = 1.0
    matrix[1, 1] = tolerance * (1.0 + 1e-12)
    inverse = svd_inverse(matrix)
    assert inverse is not None
    assert inverse[0, 0] == pytest.approx(1.0)

    matrix[1, 1] = tolerance
    assert svd_inverse(matrix) is None
