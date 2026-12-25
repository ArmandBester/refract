import type {
  NonlinearEquation,
  NonlinearNestedRelation,
  NonlinearParameterBounds,
  NonlinearWeightBy,
} from "../api/client";

export interface NonlinearEquationOption {
  key: NonlinearEquation;
  label: string;
  parameters: string[];
}

export const NONLINEAR_EQUATION_OPTIONS: NonlinearEquationOption[] = [
  { key: "linear", label: "Straight line", parameters: ["Intercept", "Slope"] },
  {
    key: "exponential_growth",
    label: "Exponential growth",
    parameters: ["Y0", "k"],
  },
  {
    key: "one_phase_decay",
    label: "One-phase decay",
    parameters: ["Plateau", "Span", "k"],
  },
  {
    key: "michaelis_menten",
    label: "Michaelis-Menten",
    parameters: ["Vmax", "Km"],
  },
  {
    key: "four_parameter_logistic",
    label: "Four-parameter logistic",
    parameters: ["Bottom", "Top", "LogEC50", "HillSlope"],
  },
  {
    key: "gaussian",
    label: "Gaussian",
    parameters: ["Baseline", "Amplitude", "Mean", "SD"],
  },
  {
    key: "two_phase_decay",
    label: "Two-phase decay",
    parameters: ["Plateau", "Span1", "k1", "Span2", "k2"],
  },
  {
    key: "three_parameter_logistic",
    label: "Three-parameter logistic",
    parameters: ["Top", "LogEC50", "HillSlope"],
  },
  {
    key: "logistic_growth",
    label: "Logistic growth",
    parameters: ["Bottom", "Top", "k", "X0"],
  },
  {
    key: "gompertz",
    label: "Gompertz",
    parameters: ["Bottom", "Top", "k", "X0"],
  },
  {
    key: "hill",
    label: "Hill",
    parameters: ["Vmax", "Kh", "h"],
  },
  {
    key: "one_site_binding",
    label: "One-site binding",
    parameters: ["Bmax", "Kd"],
  },
  {
    key: "power",
    label: "Power",
    parameters: ["a", "b"],
  },
  {
    key: "logarithmic",
    label: "Logarithmic",
    parameters: ["a", "b"],
  },
  {
    key: "quadratic",
    label: "Quadratic",
    parameters: ["a", "b", "c"],
  },
  {
    key: "exponential_decay",
    label: "Exponential decay",
    parameters: ["Y0", "k"],
  },
  {
    key: "weibull",
    label: "Weibull",
    parameters: ["Span", "Scale", "Shape"],
  },
  {
    key: "inhibitor_dose_response",
    label: "Inhibitor dose-response",
    parameters: ["Bottom", "Top", "IC50"],
  },
  {
    key: "inverse_x",
    label: "Inverse X",
    parameters: ["a", "b"],
  },
  {
    key: "sine_wave",
    label: "Sine wave",
    parameters: ["Baseline", "Amplitude", "Frequency", "Phase"],
  },
];

export const NONLINEAR_REGRESSION_EQUATION_OPTIONS: NonlinearEquationOption[] = [
  ...NONLINEAR_EQUATION_OPTIONS,
  { key: "custom", label: "User-defined equation", parameters: [] },
];

export function nonlinearEquationLabel(equation: NonlinearEquation): string {
  if (equation === "custom") return "User-defined equation";
  return (
    NONLINEAR_EQUATION_OPTIONS.find((option) => option.key === equation)?.label ??
    equation
  );
}

export function nonlinearParameterNames(equation: NonlinearEquation): string[] {
  return (
    NONLINEAR_EQUATION_OPTIONS.find((option) => option.key === equation)
      ?.parameters ?? []
  );
}

export interface NonlinearConstraintDraft {
  fixed: boolean;
  fixedValue: string;
  lower: string;
  upper: string;
}

export type NonlinearConstraintDrafts = Record<string, NonlinearConstraintDraft>;

export function emptyNonlinearConstraintDraft(): NonlinearConstraintDraft {
  return { fixed: false, fixedValue: "", lower: "", upper: "" };
}

export function emptyNonlinearConstraintDrafts(
  equation: NonlinearEquation,
  parameterNames?: string[],
): NonlinearConstraintDrafts {
  const drafts: NonlinearConstraintDrafts = {};
  for (const name of parameterNames ?? nonlinearParameterNames(equation)) {
    drafts[name] = emptyNonlinearConstraintDraft();
  }
  return drafts;
}

function draftNumber(value: number | null | undefined): string {
  return value == null ? "" : String(value);
}

export function nonlinearConstraintDraftsFromParams(
  equation: NonlinearEquation,
  params: {
    fixed_values?: Record<string, number> | null;
    bounds?: Record<string, NonlinearParameterBounds> | null;
  },
  parameterNames?: string[],
): NonlinearConstraintDrafts {
  const drafts = emptyNonlinearConstraintDrafts(equation, parameterNames);
  for (const [name, value] of Object.entries(params.fixed_values ?? {})) {
    if (drafts[name]) {
      drafts[name] = {
        fixed: true,
        fixedValue: draftNumber(value),
        lower: "",
        upper: "",
      };
    }
  }
  for (const [name, bound] of Object.entries(params.bounds ?? {})) {
    if (drafts[name] && !drafts[name].fixed) {
      drafts[name] = {
        ...drafts[name],
        lower: draftNumber(bound.lower),
        upper: draftNumber(bound.upper),
      };
    }
  }
  return drafts;
}

type ConstraintParseResult =
  | {
      fixed_values: Record<string, number> | null;
      bounds: Record<string, NonlinearParameterBounds> | null;
      error: null;
    }
  | {
      fixed_values: null;
      bounds: null;
      error: string;
    };

export function parseNonlinearConstraintDrafts(
  equation: NonlinearEquation,
  drafts: NonlinearConstraintDrafts,
  parameterNames?: string[],
): ConstraintParseResult {
  const failure = (error: string): ConstraintParseResult => ({
    fixed_values: null,
    bounds: null,
    error,
  });
  const fixedValues: Record<string, number> = {};
  const bounds: Record<string, NonlinearParameterBounds> = {};
  for (const name of parameterNames ?? nonlinearParameterNames(equation)) {
    const row = drafts[name] ?? emptyNonlinearConstraintDraft();
    if (row.fixed) {
      const raw = row.fixedValue.trim();
      const value = Number(raw);
      if (raw === "" || !Number.isFinite(value)) {
        return failure(`${name} fixed value must be a finite number.`);
      }
      fixedValues[name] = value;
      continue;
    }
    const lowerRaw = row.lower.trim();
    const upperRaw = row.upper.trim();
    const lower = lowerRaw === "" ? null : Number(lowerRaw);
    const upper = upperRaw === "" ? null : Number(upperRaw);
    if (lower !== null && !Number.isFinite(lower)) {
      return failure(`${name} lower bound must be a finite number.`);
    }
    if (upper !== null && !Number.isFinite(upper)) {
      return failure(`${name} upper bound must be a finite number.`);
    }
    if (lower !== null && upper !== null && lower >= upper) {
      return failure(`${name} lower bound must be less than its upper bound.`);
    }
    if (lower !== null || upper !== null) {
      bounds[name] = { lower, upper };
    }
  }
  return {
    fixed_values: Object.keys(fixedValues).length > 0 ? fixedValues : null,
    bounds: Object.keys(bounds).length > 0 ? bounds : null,
    error: null,
  };
}

export function selectedNonlinearSharedParameters(
  equation: NonlinearEquation,
  sharedParameters: string[],
  fixedValues?: Record<string, number> | null,
  parameterNames?: string[],
): string[] {
  return (parameterNames ?? nonlinearParameterNames(equation)).filter(
    (name) =>
      sharedParameters.includes(name) &&
      !(fixedValues && name in fixedValues),
  );
}

export const NONLINEAR_WEIGHT_OPTIONS: {
  key: NonlinearWeightBy;
  label: string;
}[] = [
  { key: "none", label: "No weighting" },
  { key: "inverse_y", label: "1/Y" },
  { key: "inverse_y_squared", label: "1/Y^2" },
  { key: "inverse_x_squared", label: "1/X^2" },
];

export function nonlinearWeightLabel(choice: NonlinearWeightBy): string {
  return (
    NONLINEAR_WEIGHT_OPTIONS.find((option) => option.key === choice)?.label ??
    choice
  );
}

export function nonlinearWeightSummary(
  choice?: NonlinearWeightBy | null,
): string {
  return choice ? `weighting ${nonlinearWeightLabel(choice)}` : "";
}

export const MAX_INTERPOLATION_TARGETS = 20;

export function interpolationTargetsDraft(
  targets?: number[] | null,
): string {
  return (targets ?? []).join(", ");
}

export function parseInterpolationTargets(text: string): {
  values: number[] | null;
  error: string | null;
} {
  const trimmed = text.trim();
  if (trimmed === "") return { values: null, error: null };
  const parts = trimmed.split(",").map((part) => part.trim());
  if (parts.some((part) => part === "")) {
    return {
      values: null,
      error: "Enter interpolation Y values as comma-separated numbers.",
    };
  }
  if (parts.length > MAX_INTERPOLATION_TARGETS) {
    return {
      values: null,
      error: `Enter at most ${MAX_INTERPOLATION_TARGETS} interpolation Y values.`,
    };
  }
  const values: number[] = [];
  for (const part of parts) {
    const value = Number(part);
    if (!Number.isFinite(value)) {
      return {
        values: null,
        error: "Interpolation Y values must be finite numbers.",
      };
    }
    values.push(value);
  }
  return { values, error: null };
}

export function nonlinearInterpolationSummary(
  targets?: number[] | null,
): string {
  return targets?.length
    ? `interpolated Y = ${targets.join(", ")}`
    : "";
}

export function nonlinearSharedSummary(
  sharedParameters?: string[] | null,
): string {
  return sharedParameters?.length
    ? `shared ${sharedParameters.join(", ")}`
    : "";
}

export const NONLINEAR_NESTED_OPTIONS: {
  key: NonlinearNestedRelation;
  label: string;
}[] = [
  { key: "none", label: "No nested F test" },
  { key: "a_in_b", label: "Model A nested in Model B" },
  { key: "b_in_a", label: "Model B nested in Model A" },
];

export function nonlinearNestedLabel(relation: NonlinearNestedRelation): string {
  return (
    NONLINEAR_NESTED_OPTIONS.find((option) => option.key === relation)?.label ??
    relation
  );
}

export function parseNonlinearInitialValues(
  equation: NonlinearEquation,
  drafts: Record<string, string>,
  fixedValues?: Record<string, number> | null,
  parameterNames?: string[],
): { initial_values: Record<string, number> | null; error: string | null } {
  const freeNames = (parameterNames ?? nonlinearParameterNames(equation)).filter(
    (name) => !(fixedValues && name in fixedValues),
  );
  const filled = freeNames.filter((name) => (drafts[name] ?? "").trim() !== "");
  if (filled.length === 0) return { initial_values: null, error: null };
  if (filled.length !== freeNames.length) {
    return {
      initial_values: null,
      error:
        "Initial values must be given for every free parameter, or leave all blank.",
    };
  }
  const initialValues: Record<string, number> = {};
  for (const name of freeNames) {
    const raw = (drafts[name] ?? "").trim();
    const value = Number(raw);
    if (raw === "" || !Number.isFinite(value)) {
      return {
        initial_values: null,
        error: `${name} initial value must be a finite number.`,
      };
    }
    initialValues[name] = value;
  }
  return { initial_values: initialValues, error: null };
}

export function nonlinearConstraintSummary(
  fixedValues?: Record<string, number> | null,
  bounds?: Record<string, NonlinearParameterBounds> | null,
): string {
  const parts: string[] = [];
  const fixedEntries = Object.entries(fixedValues ?? {});
  if (fixedEntries.length > 0) {
    parts.push(
      `fixed ${fixedEntries.map(([name, value]) => `${name} = ${value}`).join(", ")}`,
    );
  }
  const boundParts = Object.entries(bounds ?? {})
    .map(([name, bound]) => {
      const lower = bound.lower ?? null;
      const upper = bound.upper ?? null;
      if (lower !== null && upper !== null) return `${name} [${lower}, ${upper}]`;
      if (lower !== null) return `${name} >= ${lower}`;
      if (upper !== null) return `${name} <= ${upper}`;
      return null;
    })
    .filter((part): part is string => part !== null);
  if (boundParts.length > 0) {
    parts.push(`bounds ${boundParts.join(", ")}`);
  }
  return parts.join("; ");
}
