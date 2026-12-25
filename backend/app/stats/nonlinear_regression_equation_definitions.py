"""Equation table for one-click nonlinear regression."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

NonlinearEquation = Literal[
    "linear",
    "exponential_growth",
    "one_phase_decay",
    "michaelis_menten",
    "four_parameter_logistic",
    "gaussian",
    "two_phase_decay",
    "three_parameter_logistic",
    "logistic_growth",
    "gompertz",
    "hill",
    "one_site_binding",
    "power",
    "logarithmic",
    "quadratic",
    "exponential_decay",
    "weibull",
    "inhibitor_dose_response",
    "inverse_x",
    "sine_wave",
    "custom",
]


@dataclass(frozen=True)
class EquationDefinition:
    key: NonlinearEquation
    label: str
    formula: str
    parameters: tuple[str, ...]


EQUATIONS: dict[NonlinearEquation, EquationDefinition] = {
    "linear": EquationDefinition(
        key="linear",
        label="straight line",
        formula="Y = Intercept + Slope * X",
        parameters=("Intercept", "Slope"),
    ),
    "exponential_growth": EquationDefinition(
        key="exponential_growth",
        label="exponential growth",
        formula="Y = Y0 * exp(k * X)",
        parameters=("Y0", "k"),
    ),
    "one_phase_decay": EquationDefinition(
        key="one_phase_decay",
        label="one-phase decay",
        formula="Y = Plateau + Span * exp(-k * X)",
        parameters=("Plateau", "Span", "k"),
    ),
    "michaelis_menten": EquationDefinition(
        key="michaelis_menten",
        label="Michaelis-Menten",
        formula="Y = Vmax * X / (Km + X)",
        parameters=("Vmax", "Km"),
    ),
    "four_parameter_logistic": EquationDefinition(
        key="four_parameter_logistic",
        label="four-parameter logistic",
        formula="Y = Bottom + (Top - Bottom) / (1 + 10^((LogEC50 - X) * HillSlope))",
        parameters=("Bottom", "Top", "LogEC50", "HillSlope"),
    ),
    "gaussian": EquationDefinition(
        key="gaussian",
        label="Gaussian",
        formula="Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)",
        parameters=("Baseline", "Amplitude", "Mean", "SD"),
    ),
    "two_phase_decay": EquationDefinition(
        key="two_phase_decay",
        label="two-phase decay",
        formula="Y = Plateau + Span1*exp(-k1*X) + Span2*exp(-k2*X)",
        parameters=("Plateau", "Span1", "k1", "Span2", "k2"),
    ),
    "three_parameter_logistic": EquationDefinition(
        key="three_parameter_logistic",
        label="three-parameter logistic",
        formula="Y = Top / (1 + 10^((LogEC50 - X) * HillSlope))",
        parameters=("Top", "LogEC50", "HillSlope"),
    ),
    "logistic_growth": EquationDefinition(
        key="logistic_growth",
        label="logistic growth",
        formula="Y = Bottom + (Top - Bottom) / (1 + exp(-k * (X - X0)))",
        parameters=("Bottom", "Top", "k", "X0"),
    ),
    "gompertz": EquationDefinition(
        key="gompertz",
        label="Gompertz",
        formula="Y = Bottom + (Top - Bottom) * exp(-exp(-k * (X - X0)))",
        parameters=("Bottom", "Top", "k", "X0"),
    ),
    "hill": EquationDefinition(
        key="hill",
        label="Hill",
        formula="Y = Vmax * X^h / (Kh^h + X^h)",
        parameters=("Vmax", "Kh", "h"),
    ),
    "one_site_binding": EquationDefinition(
        key="one_site_binding",
        label="one-site binding",
        formula="Y = Bmax * X / (Kd + X)",
        parameters=("Bmax", "Kd"),
    ),
    "power": EquationDefinition(
        key="power",
        label="power",
        formula="Y = a * X^b",
        parameters=("a", "b"),
    ),
    "logarithmic": EquationDefinition(
        key="logarithmic",
        label="logarithmic",
        formula="Y = a + b * ln(X)",
        parameters=("a", "b"),
    ),
    "quadratic": EquationDefinition(
        key="quadratic",
        label="quadratic",
        formula="Y = a + b*X + c*X^2",
        parameters=("a", "b", "c"),
    ),
    "exponential_decay": EquationDefinition(
        key="exponential_decay",
        label="exponential decay",
        formula="Y = Y0 * exp(-k * X)",
        parameters=("Y0", "k"),
    ),
    "weibull": EquationDefinition(
        key="weibull",
        label="Weibull",
        formula="Y = Span * exp(-(X / Scale)^Shape)",
        parameters=("Span", "Scale", "Shape"),
    ),
    "inhibitor_dose_response": EquationDefinition(
        key="inhibitor_dose_response",
        label="inhibitor dose-response",
        formula="Y = Bottom + (Top - Bottom) / (1 + X / IC50)",
        parameters=("Bottom", "Top", "IC50"),
    ),
    "inverse_x": EquationDefinition(
        key="inverse_x",
        label="inverse X",
        formula="Y = a + b / X",
        parameters=("a", "b"),
    ),
    "sine_wave": EquationDefinition(
        key="sine_wave",
        label="sine wave",
        formula="Y = Baseline + Amplitude * sin(Frequency * X + Phase)",
        parameters=("Baseline", "Amplitude", "Frequency", "Phase"),
    ),
}

EQUATION_KEYS: tuple[NonlinearEquation, ...] = tuple(EQUATIONS)


def equation_x_rule(equation: NonlinearEquation) -> str | None:
    """Return the X restriction for an equation: positive, nonzero, or none."""
    if equation in {"power", "logarithmic"}:
        return "positive"
    if equation == "inverse_x":
        return "nonzero"
    return None


def equation_x_excluded(equation: NonlinearEquation, xs: np.ndarray) -> np.ndarray:
    """Return a mask of X values that the equation cannot evaluate."""
    x_array = np.asarray(xs, dtype=float)
    rule = equation_x_rule(equation)
    if rule == "positive":
        return np.asarray(x_array <= 0.0, dtype=bool)
    if rule == "nonzero":
        return np.asarray(x_array == 0.0, dtype=bool)
    return np.asarray(np.zeros_like(x_array, dtype=bool), dtype=bool)


__all__ = [
    "EQUATION_KEYS",
    "EQUATIONS",
    "EquationDefinition",
    "NonlinearEquation",
    "equation_x_excluded",
    "equation_x_rule",
]
