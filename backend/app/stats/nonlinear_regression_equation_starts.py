"""Deterministic starting values for one-click nonlinear equations."""

from __future__ import annotations

import math

import numpy as np

from app.stats.nonlinear_regression_equation_definitions import NonlinearEquation


def _median_scale(xs: np.ndarray, x_span: float) -> float:
    scale = float(np.median(np.abs(xs)))
    if scale == 0.0:
        scale = x_span / 2.0 if x_span > 0 else 1.0
    return scale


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
        fixed = fixed_values or {}
        sxx = float(np.sum((xs - x_mean) ** 2))
        if "Slope" in fixed:
            slope = float(fixed["Slope"])
            intercept = float(np.mean(ys - slope * xs))
        elif "Intercept" in fixed:
            intercept = float(fixed["Intercept"])
            slope = float(np.sum((xs - x_mean) * (ys - intercept)) / sxx) if sxx > 0 else 0.0
        else:
            y_mean = float(ys.mean())
            slope = float(np.sum((xs - x_mean) * (ys - y_mean)) / sxx) if sxx > 0 else 0.0
            intercept = y_mean - slope * x_mean
        return {"Intercept": intercept, "Slope": slope}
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
    if equation == "two_phase_decay":
        plateau = float(ys[int(np.argmax(xs))])
        span = float(ys[int(np.argmin(xs))]) - plateau
        if span == 0.0:
            span = y_span if y_span != 0.0 else 1.0
        scale = x_span if x_span > 0 else 1.0
        return {
            "Plateau": plateau,
            "Span1": span * 0.6,
            "k1": 4.0 / scale,
            "Span2": span * 0.4,
            "k2": 0.5 / scale,
        }
    if equation == "three_parameter_logistic":
        top = y_max if y_max != 0 else 1.0
        return {
            "Top": top,
            "LogEC50": float(np.median(xs)),
            "HillSlope": 1.0,
        }
    if equation == "logistic_growth":
        top = y_max if y_max != y_min else y_min + 1.0
        return {
            "Bottom": y_min,
            "Top": top,
            "k": 4.0 / x_span if x_span > 0 else 1.0,
            "X0": (x_min + x_max) / 2.0,
        }
    if equation == "gompertz":
        top = y_max if y_max != y_min else y_min + 1.0
        return {
            "Bottom": y_min,
            "Top": top,
            "k": 4.0 / x_span if x_span > 0 else 1.0,
            "X0": (x_min + x_max) / 2.0,
        }
    if equation == "hill":
        vmax = y_max if y_max != 0 else 1.0
        return {"Vmax": vmax, "Kh": _median_scale(xs, x_span), "h": 1.0}
    if equation == "one_site_binding":
        bmax = y_max if y_max > 0 else abs(y_max) if y_max != 0 else 1.0
        return {"Bmax": bmax, "Kd": _median_scale(xs, x_span)}
    if equation == "power":
        ratio = ys / xs
        a = float(np.median(ratio))
        if not math.isfinite(a) or a == 0.0:
            a = 1.0
        return {"a": a, "b": 1.0}
    if equation == "logarithmic":
        logs = np.log(np.where(xs > 0.0, xs, 1e-300))
        log_mean = float(logs.mean())
        y_mean = float(ys.mean())
        sxx = float(np.sum((logs - log_mean) ** 2))
        b = float(np.sum((logs - log_mean) * (ys - y_mean)) / sxx) if sxx > 0 else 0.0
        a = y_mean - b * log_mean
        if not (math.isfinite(a) and math.isfinite(b)):
            a, b = y_mean, 0.0
        return {"a": a, "b": b}
    if equation == "quadratic":
        design = np.column_stack([np.ones_like(xs), xs, xs * xs])
        try:
            coefficients, *_ = np.linalg.lstsq(design, ys, rcond=None)
            a, b, c = (float(value) for value in coefficients)
            if all(math.isfinite(value) for value in (a, b, c)):
                return {"a": a, "b": b, "c": c}
        except np.linalg.LinAlgError:
            pass
        return {"a": float(np.mean(ys)), "b": 0.0, "c": 0.0}
    if equation == "exponential_decay":
        y_start = float(ys[int(np.argmin(xs))])
        y_end = float(ys[int(np.argmax(xs))])
        if abs(y_start) < 1e-6:
            y_start = 1.0
        default_k = 1.0 / x_span if x_span > 0 else 1.0
        k = (
            -math.log(abs(y_end / y_start)) / x_span
            if y_start * y_end > 0 and x_span > 0
            else default_k
        )
        return {"Y0": y_start, "k": k if abs(k) >= 1e-6 else default_k}
    if equation == "weibull":
        span = float(ys[int(np.argmin(xs))])
        if abs(span) < 1e-6:
            span = 1.0
        return {"Span": span, "Scale": _median_scale(xs, x_span), "Shape": 1.0}
    if equation == "inhibitor_dose_response":
        top = y_max if y_max != y_min else y_min + 1.0
        return {"Bottom": y_min, "Top": top, "IC50": _median_scale(xs, x_span)}
    if equation == "inverse_x":
        reciprocal = 1.0 / xs
        design = np.column_stack([np.ones_like(reciprocal), reciprocal])
        try:
            coefficients, *_ = np.linalg.lstsq(design, ys, rcond=None)
            a, b = (float(value) for value in coefficients)
            if math.isfinite(a) and math.isfinite(b):
                return {"a": a, "b": b}
        except np.linalg.LinAlgError:
            pass
        return {"a": float(np.mean(ys)), "b": 0.0}
    if equation == "sine_wave":
        return {
            "Baseline": float(np.mean(ys)),
            "Amplitude": y_span / 2.0 if y_span > 0 else 1.0,
            "Frequency": (2.0 * math.pi) / x_span if x_span > 0 else 1.0,
            "Phase": 0.0,
        }
    raise ValueError(f"Unknown equation: {equation}")


__all__ = ["default_initial_values"]
