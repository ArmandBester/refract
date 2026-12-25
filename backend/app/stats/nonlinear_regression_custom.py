"""User-defined nonlinear equations through the safe AST evaluator."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, model_validator

from app.fitting.safe_expr import compile_expression
from app.stats.nonlinear_regression_equation_definitions import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_equation_eval import evaluate_equation

Evaluator = Callable[[np.ndarray, dict[str, float]], np.ndarray]


class CustomEquation(BaseModel):
    """Explicit user-defined equation as an expression and parameter names."""

    expression: str
    parameters: list[str]

    @model_validator(mode="after")
    def _validate_expression(self) -> CustomEquation:
        self.expression = self.expression.strip()
        if len(self.parameters) == 0:
            raise ValueError("At least one parameter is required.")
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
    custom: bool = False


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
            custom=True,
        )
    definition = EQUATIONS[equation]
    return ResolvedNonlinearEquation(
        equation=equation,
        label=definition.label,
        formula=definition.formula,
        parameters=definition.parameters,
        evaluate=lambda xs, values: evaluate_equation(equation, xs, values),
    )


__all__ = ["CustomEquation", "ResolvedNonlinearEquation", "resolve_equation"]
