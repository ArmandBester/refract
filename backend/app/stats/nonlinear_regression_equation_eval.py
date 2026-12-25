"""Safe evaluation of one-click nonlinear equations."""

from __future__ import annotations

import numpy as np

from app.stats.nonlinear_regression_equation_definitions import NonlinearEquation


def _clipped_exp(values: np.ndarray) -> np.ndarray:
    return np.asarray(np.exp(np.clip(values, -700.0, 700.0)), dtype=float)


def _safe_denominator(values: np.ndarray) -> np.ndarray:
    magnitude = np.abs(values)
    safe = np.where(magnitude < 1e-300, np.where(values < 0.0, -1e-300, 1e-300), values)
    return np.asarray(safe, dtype=float)


def _positive_power(values: np.ndarray, exponent: float) -> np.ndarray:
    x_array = np.asarray(values, dtype=float)
    positive = x_array > 0.0
    logs = np.log(np.where(positive, x_array, 1.0))
    powers = np.exp(np.clip(exponent * logs, -700.0, 700.0))
    return np.asarray(np.where(positive, powers, 0.0), dtype=float)


def _sigmoid(values: np.ndarray) -> np.ndarray:
    return np.asarray(1.0 / (1.0 + np.exp(-np.clip(values, -700.0, 700.0))), dtype=float)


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
        if equation == "two_phase_decay":
            return (
                values["Plateau"]
                + values["Span1"] * _clipped_exp(-values["k1"] * x)
                + values["Span2"] * _clipped_exp(-values["k2"] * x)
            )
        if equation == "three_parameter_logistic":
            exponent = np.clip((values["LogEC50"] - x) * values["HillSlope"], -300.0, 300.0)
            return np.asarray(values["Top"] / (1.0 + np.power(10.0, exponent)), dtype=float)
        if equation == "logistic_growth":
            sigmoid = _sigmoid(values["k"] * (x - values["X0"]))
            return values["Bottom"] + (values["Top"] - values["Bottom"]) * sigmoid
        if equation == "gompertz":
            inner = _clipped_exp(-values["k"] * (x - values["X0"]))
            return values["Bottom"] + (values["Top"] - values["Bottom"]) * _clipped_exp(-inner)
        if equation == "hill":
            x_power = _positive_power(x, values["h"])
            kh = max(abs(values["Kh"]), 1e-300)
            kh_power = float(np.exp(np.clip(values["h"] * np.log(kh), -700.0, 700.0)))
            denominator = _safe_denominator(kh_power + x_power)
            return np.asarray(values["Vmax"] * x_power / denominator, dtype=float)
        if equation == "one_site_binding":
            denominator = values["Kd"] + x
            return np.asarray(values["Bmax"] * x / _safe_denominator(denominator), dtype=float)
        if equation == "power":
            return np.asarray(values["a"] * _positive_power(x, values["b"]), dtype=float)
        if equation == "logarithmic":
            logs = np.log(np.where(x > 0.0, x, 1e-300))
            return np.asarray(values["a"] + values["b"] * logs, dtype=float)
        if equation == "quadratic":
            return np.asarray(values["a"] + values["b"] * x + values["c"] * x * x, dtype=float)
        if equation == "exponential_decay":
            return np.asarray(values["Y0"] * _clipped_exp(-values["k"] * x), dtype=float)
        if equation == "weibull":
            scale = values["Scale"]
            safe_scale = scale if abs(scale) > 1e-300 else 1e-300
            ratio = np.abs(x / safe_scale)
            powered = _positive_power(ratio, values["Shape"])
            return np.asarray(values["Span"] * _clipped_exp(-powered), dtype=float)
        if equation == "inhibitor_dose_response":
            ic50 = values["IC50"]
            safe_ic50 = ic50 if abs(ic50) > 1e-300 else 1e-300
            denominator = _safe_denominator(1.0 + x / safe_ic50)
            return np.asarray(
                values["Bottom"] + (values["Top"] - values["Bottom"]) / denominator,
                dtype=float,
            )
        if equation == "inverse_x":
            return np.asarray(values["a"] + values["b"] / _safe_denominator(x), dtype=float)
        if equation == "sine_wave":
            return np.asarray(
                values["Baseline"]
                + values["Amplitude"] * np.sin(values["Frequency"] * x + values["Phase"]),
                dtype=float,
            )
        raise ValueError(f"Unknown equation: {equation}")


__all__ = ["evaluate_equation"]
