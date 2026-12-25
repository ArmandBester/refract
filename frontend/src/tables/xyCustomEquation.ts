import type { CustomEquation } from "../api/client";
import { parseNonlinearInitialValues } from "./nonlinearEquations";

export function customParameterNamesFromDraft(draft: string): string[] {
  return draft
    .split(",")
    .map((name) => name.trim())
    .filter((name) => name !== "");
}

export function initialValueDrafts(
  values?: Record<string, number> | null,
): Record<string, string> {
  return Object.fromEntries(
    Object.entries(values ?? {}).map(([name, value]) => [name, String(value)]),
  );
}

type CustomEquationParseResult =
  | {
      custom_equation: CustomEquation;
      initial_values: Record<string, number>;
      error: null;
    }
  | {
      custom_equation: null;
      initial_values: null;
      error: string;
    };

export function buildCustomEquation(
  expression: string,
  parameterNames: string[],
  initialDraft: Record<string, string>,
  fixedValues: Record<string, number> | null,
): CustomEquationParseResult {
  const failure = (error: string): CustomEquationParseResult => ({
    custom_equation: null,
    initial_values: null,
    error,
  });
  if (expression.trim() === "") {
    return failure("Enter an expression for the custom equation.");
  }
  if (parameterNames.length === 0) {
    return failure("Enter at least one parameter name for the custom equation.");
  }
  const initial = parseNonlinearInitialValues(
    "custom",
    initialDraft,
    fixedValues,
    parameterNames,
  );
  if (initial.error !== null) return failure(initial.error);
  const freeCount = parameterNames.filter(
    (name) => !(fixedValues && name in fixedValues),
  ).length;
  if (freeCount > 0 && initial.initial_values === null) {
    return failure(
      "Initial values are required for every free parameter of a custom equation.",
    );
  }
  return {
    custom_equation: {
      expression: expression.trim(),
      parameters: parameterNames,
    },
    initial_values: initial.initial_values ?? {},
    error: null,
  };
}
