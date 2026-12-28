from __future__ import annotations

import numpy as np

from app.stats.nonlinear_regression_equation_starts import default_initial_values


def test_quadratic_start_falls_back_for_non_finite_input() -> None:
    xs = np.array([1.0, 2.0, float("nan"), 4.0])
    ys = np.array([1.0, 2.0, 3.0, 4.0])
    values = default_initial_values("quadratic", xs, ys)
    assert values == {"a": 2.5, "b": 0.0, "c": 0.0}


def test_inverse_x_start_falls_back_for_non_finite_input() -> None:
    xs = np.array([1.0, 2.0, float("nan"), 4.0])
    ys = np.array([1.0, 2.0, 3.0, 4.0])
    values = default_initial_values("inverse_x", xs, ys)
    assert values == {"a": 2.5, "b": 0.0}
