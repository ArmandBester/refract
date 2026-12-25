"""Equation definitions, safe evaluation, and starting values for curve fitting."""

from __future__ import annotations

from app.stats.nonlinear_regression_equation_definitions import (
    EQUATION_KEYS,
    EQUATIONS,
    NONZERO_X_EQUATIONS,
    POSITIVE_X_EQUATIONS,
    EquationDefinition,
    NonlinearEquation,
    equation_x_excluded,
)
from app.stats.nonlinear_regression_equation_eval import evaluate_equation
from app.stats.nonlinear_regression_equation_starts import default_initial_values

__all__ = [
    "EQUATION_KEYS",
    "EQUATIONS",
    "NONZERO_X_EQUATIONS",
    "POSITIVE_X_EQUATIONS",
    "EquationDefinition",
    "NonlinearEquation",
    "default_initial_values",
    "equation_x_excluded",
    "evaluate_equation",
]
