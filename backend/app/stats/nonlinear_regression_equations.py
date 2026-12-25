"""Equation definitions, safe evaluation, and starting values for curve fitting."""

from __future__ import annotations

import math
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
}


def _clipped_exp(values: np.ndarray) -> np.ndarray:
    return np.asarray(np.exp(np.clip(values, -700.0, 700.0)), dtype=float)


EQUATION_KEYS: tuple[NonlinearEquation, ...] = tuple(EQUATIONS)


def evaluate_equation(
    equation: NonlinearEquation,
    x: np.ndarray,
    values: dict[str, float],
) -> np.ndarray:
    """Evaluate one equation at X with guards against overflow and division by zero."""
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        if equation == "linear":
            return values["Intercept"] + values["Slope"] * x
        if equation == "exponential_growth":
            return values["Y0"] * _clipped_exp(values["k"] * x)
        if equation == "one_phase_decay":
            return values["Plateau"] + values["Span"] * _clipped_exp(-values["k"] * x)
        if equation == "michaelis_menten":
            denominator = values["Km"] + x
            safe = np.where(np.abs(denominator) < 1e-300, 1e-300, denominator)
            return np.asarray(values["Vmax"] * x / safe, dtype=float)
        if equation == "four_parameter_logistic":
            exponent = np.clip((values["LogEC50"] - x) * values["HillSlope"], -300.0, 300.0)
            return values["Bottom"] + (values["Top"] - values["Bottom"]) / (
                1.0 + np.power(10.0, exponent)
            )
        if equation == "gaussian":
            sd = values["SD"]
            safe_sd = sd if abs(sd) > 1e-300 else 1e-300
            z = (x - values["Mean"]) / safe_sd
            return values["Baseline"] + values["Amplitude"] * np.exp(-0.5 * z * z)
        raise ValueError(f"Unknown equation: {equation}")


def default_initial_values(
    equation: NonlinearEquation,
    xs: np.ndarray,
    ys: np.ndarray,
    fixed_values: dict[str, float] | None = None,
) -> dict[str, float]:
    """Return deterministic starting values from the observed X and Y range."""
    x_min = float(xs.min())
    x_max = float(xs.max())
    x_span = x_max - x_min
    y_min = float(ys.min())
    y_max = float(ys.max())
    y_span = y_max - y_min
    if equation == "linear":
        x_mean = float(xs.mean())
        y_mean = float(ys.mean())
        fixed = fixed_values or {}
        if "Slope" in fixed:
            slope = float(fixed["Slope"])
            intercept = float(np.mean(ys - slope * xs))
            return {"Intercept": intercept, "Slope": slope}
        if "Intercept" in fixed:
            intercept = float(fixed["Intercept"])
            sxx = float(np.sum((xs - x_mean) ** 2))
            slope = float(np.sum((xs - x_mean) * (ys - intercept)) / sxx) if sxx > 0 else 0.0
            return {"Intercept": intercept, "Slope": slope}
        sxx = float(np.sum((xs - x_mean) ** 2))
        slope = float(np.sum((xs - x_mean) * (ys - y_mean)) / sxx) if sxx > 0 else 0.0
        return {"Intercept": y_mean - slope * x_mean, "Slope": slope}
    if equation == "exponential_growth":
        y_start = float(ys[int(np.argmin(xs))])
        y_end = float(ys[int(np.argmax(xs))])
        if abs(y_start) < 1e-6:
            y_start = 1.0
        default_k = 1.0 / x_span if x_span > 0 else 1.0
        k = (
            math.log(abs(y_end / y_start)) / x_span
            if y_start * y_end > 0 and x_span > 0
            else default_k
        )
        return {"Y0": y_start, "k": k if abs(k) >= 1e-6 else default_k}
    if equation == "one_phase_decay":
        plateau = float(ys[int(np.argmax(xs))])
        span = float(ys[int(np.argmin(xs))]) - plateau
        if span == 0.0:
            span = y_span if y_span != 0.0 else 1.0
        k = 1.0 / x_span if x_span > 0 else 1.0
        return {"Plateau": plateau, "Span": span, "k": k}
    if equation == "michaelis_menten":
        vmax = y_max if y_max > 0 else abs(y_max) if y_max != 0 else 1.0
        km = float(np.median(np.abs(xs)))
        if km == 0.0:
            km = x_span / 2.0 if x_span > 0 else 1.0
        return {"Vmax": vmax, "Km": km}
    if equation == "four_parameter_logistic":
        top = y_max if y_max != y_min else y_min + 1.0
        return {
            "Bottom": y_min,
            "Top": top,
            "LogEC50": float(np.median(xs)),
            "HillSlope": 1.0,
        }
    if equation == "gaussian":
        amplitude = y_span if y_span != 0.0 else 1.0
        sd = x_span / 4.0 if x_span > 0 else 1.0
        return {
            "Baseline": y_min,
            "Amplitude": amplitude,
            "Mean": float(xs[int(np.argmax(ys))]),
            "SD": sd,
        }
    raise ValueError(f"Unknown equation: {equation}")


__all__ = [
    "EQUATION_KEYS",
    "EQUATIONS",
    "EquationDefinition",
    "NonlinearEquation",
    "default_initial_values",
    "evaluate_equation",
]
