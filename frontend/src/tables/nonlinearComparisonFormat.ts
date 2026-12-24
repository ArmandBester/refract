import type { AssumptionCheck } from "../api/client";

export function formatNumber(
  value: number | null | undefined,
  digits = 6,
): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  return Number(value.toPrecision(digits)).toString();
}

export function formatP(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  if (value !== 0 && Math.abs(value) < 0.0001) return value.toExponential(3);
  return formatNumber(value, 4);
}

export function formatInterval(
  lower: number | null,
  upper: number | null,
): string {
  if (lower === null || upper === null) return "—";
  return `[${formatNumber(lower)}, ${formatNumber(upper)}]`;
}

export function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

export function formatInitialValues(
  initialValues: Record<string, number>,
): string {
  return Object.entries(initialValues)
    .map(([name, value]) => `${name} = ${formatNumber(value)}`)
    .join(", ");
}

export interface ComparisonFitSummary {
  equation_label: string;
  available: boolean;
  n: number;
  fitted_parameter_count: number;
  residual_degrees_of_freedom: number | null;
  rss: number | null;
  r_squared: number | null;
  adjusted_r_squared: number | null;
  residual_standard_error: number | null;
  aic: number | null;
  aicc: number | null;
  note?: string | null;
}
