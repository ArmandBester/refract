import type { NonlinearEquation } from "../api/client";

export interface NonlinearEquationOption {
  key: NonlinearEquation;
  label: string;
  formula: string;
}

export const NONLINEAR_EQUATION_OPTIONS: NonlinearEquationOption[] = [
  {
    key: "linear",
    label: "Straight line",
    formula: "Y = Intercept + Slope * X",
  },
  {
    key: "exponential_growth",
    label: "Exponential growth",
    formula: "Y = Y0 * exp(k * X)",
  },
  {
    key: "one_phase_decay",
    label: "One-phase decay",
    formula: "Y = Plateau + Span * exp(-k * X)",
  },
  {
    key: "michaelis_menten",
    label: "Michaelis-Menten",
    formula: "Y = Vmax * X / (Km + X)",
  },
  {
    key: "four_parameter_logistic",
    label: "Four-parameter logistic",
    formula: "Y = Bottom + (Top - Bottom) / (1 + 10^((LogEC50 - X) * HillSlope))",
  },
  {
    key: "gaussian",
    label: "Gaussian",
    formula: "Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)",
  },
];

export function nonlinearEquationLabel(equation: NonlinearEquation): string {
  return (
    NONLINEAR_EQUATION_OPTIONS.find((option) => option.key === equation)?.label ??
    equation
  );
}
