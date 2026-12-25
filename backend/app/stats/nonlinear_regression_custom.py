"""User-defined nonlinear equations through the safe AST evaluator."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, Field, model_validator

from app.fitting.safe_expr import compile_expression
from app.stats.nonlinear_regression_equation_definitions import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_equation_eval import evaluate_equation

Evaluator = Callable[[np.ndarray, dict[str, float]], np.ndarray]


class CustomEquation(BaseModel):
    """Explicit user-defined equation as an expression and parameter names."""

    expression: str
    parameters: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_expression(self) -> CustomEquation:
        self.expression = self.expression.strip()
        compile_expression(self.expression, self.parameters)
        return self


@dataclass(frozen=True)
class ResolvedNonlinearEquation:
    """Built-in or user-defined equation ready for fitting."""

    equation: NonlinearEquation
    label: str
    formula: str
    parameters: tuple[str, ...]
    evaluate: Evaluator


def validate_custom_options(
    equation: NonlinearEquation,
    custom_equation: CustomEquation | None,
    initial_values: dict[str, float] | None,
    fixed_values: dict[str, float] | None,
    *,
    shared_parameters: list[str] | None = None,
    interpolation_y: list[float] | None = None,
) -> tuple[str, ...] | None:
    """Validate custom equation presence and unsupported options; return its parameters."""
    if equation != "custom":
        if custom_equation is not None:
            raise ValueError('custom_equation can only be used when equation is "custom".')
        return None
    if custom_equation is None:
        raise ValueError("custom_equation is required when equation is custom.")
    parameters = tuple(custom_equation.parameters)
    if interpolation_y:
        raise ValueError("Interpolation is not supported for custom equations.")
    if shared_parameters:
        raise ValueError("Shared parameters are not supported for custom equations.")
    fixed = fixed_values or {}
    free_count = sum(name not in fixed for name in parameters)
    if free_count > 0 and initial_values is None:
        raise ValueError("Custom equations require initial values for every free parameter.")
    return parameters


def resolve_equation(
    equation: NonlinearEquation,
    custom_equation: CustomEquation | None,
) -> ResolvedNonlinearEquation:
    """Return label, formula, parameter names, and evaluator for one fit."""
    if equation == "custom":
        if custom_equation is None:
            raise ValueError("A user-defined equation requires custom_equation.")
        return ResolvedNonlinearEquation(
            equation="custom",
            label="user-defined equation",
            formula=f"Y = {custom_equation.expression}",
            parameters=tuple(custom_equation.parameters),
            evaluate=compile_expression(custom_equation.expression, custom_equation.parameters),
        )
    definition = EQUATIONS[equation]
    return ResolvedNonlinearEquation(
        equation=equation,
        label=definition.label,
        formula=definition.formula,
        parameters=definition.parameters,
        evaluate=lambda xs, values: evaluate_equation(equation, xs, values),
    )


__all__ = [
    "CustomEquation",
    "ResolvedNonlinearEquation",
    "resolve_equation",
    "validate_custom_options",
]
