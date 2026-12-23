import type { NonlinearEquation } from "../api/client";

export interface NonlinearEquationOption {
  key: NonlinearEquation;
  label: string;
}

export const NONLINEAR_EQUATION_OPTIONS: NonlinearEquationOption[] = [
  { key: "linear", label: "Straight line" },
  { key: "exponential_growth", label: "Exponential growth" },
  { key: "one_phase_decay", label: "One-phase decay" },
  { key: "michaelis_menten", label: "Michaelis-Menten" },
  { key: "four_parameter_logistic", label: "Four-parameter logistic" },
  { key: "gaussian", label: "Gaussian" },
];

export function nonlinearEquationLabel(equation: NonlinearEquation): string {
  return (
    NONLINEAR_EQUATION_OPTIONS.find((option) => option.key === equation)?.label ??
    equation
  );
}
