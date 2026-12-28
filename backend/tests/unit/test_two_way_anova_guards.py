from __future__ import annotations

import math

import numpy as np

from app.stats.two_way_anova import _sse_for_design


def test_sse_for_design_returns_nan_for_non_finite_input() -> None:
    x = np.array([[1.0, 2.0], [3.0, float("nan")]], dtype=float)
    y = np.array([1.0, 2.0], dtype=float)
    sse, rank = _sse_for_design(y, x)
    assert math.isnan(sse)
    assert rank == 0
