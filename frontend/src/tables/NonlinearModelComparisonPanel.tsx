import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNonlinearModelComparison,
  type CustomEquation,
  type NonlinearEquation,
  type NonlinearModelComparisonParams,
  type NonlinearNestedRelation,
  type NonlinearWeightBy,
} from "../api/client";
import NonlinearConstraintControls from "./NonlinearConstraintControls";
import {
  NONLINEAR_NESTED_OPTIONS,
  NONLINEAR_REGRESSION_EQUATION_OPTIONS,
  NONLINEAR_WEIGHT_OPTIONS,
  emptyNonlinearConstraintDrafts,
  nonlinearParameterNames,
  parseNonlinearConstraintDrafts,
  parseNonlinearInitialValues,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";
import NonlinearModelComparisonResultView from "./NonlinearModelComparisonResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";
import { buildCustomEquation, customParameterNamesFromDraft } from "./xyCustomEquation";
import XyCustomEquationFields from "./XyCustomEquationFields";

const DEFAULT_PARAMS: NonlinearModelComparisonParams = {
  model_a: { equation: "one_phase_decay" },
  model_b: { equation: "linear" },
  nested: "none",
  weight_by: "none",
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Nonlinear model comparison could not be computed.";
}

export default function NonlinearModelComparisonPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [equationA, setEquationA] = useState<NonlinearEquation>(
    DEFAULT_PARAMS.model_a.equation,
  );
  const [equationB, setEquationB] = useState<NonlinearEquation>(
    DEFAULT_PARAMS.model_b.equation,
  );
  const [draftsA, setDraftsA] = useState<NonlinearConstraintDrafts>(() =>
    emptyNonlinearConstraintDrafts(DEFAULT_PARAMS.model_a.equation),
  );
  const [draftsB, setDraftsB] = useState<NonlinearConstraintDrafts>(() =>
    emptyNonlinearConstraintDrafts(DEFAULT_PARAMS.model_b.equation),
  );
  const [initialA, setInitialA] = useState<Record<string, string>>({});
  const [initialB, setInitialB] = useState<Record<string, string>>({});
  const [customExpressionA, setCustomExpressionA] = useState("");
  const [customParametersDraftA, setCustomParametersDraftA] = useState("a, b");
  const [customExpressionB, setCustomExpressionB] = useState("");
  const [customParametersDraftB, setCustomParametersDraftB] = useState("a, b");
  const [nested, setNested] = useState<NonlinearNestedRelation>(
    DEFAULT_PARAMS.nested,
  );
  const [weightBy, setWeightBy] = useState<NonlinearWeightBy>(
    DEFAULT_PARAMS.weight_by,
  );
  const [confidencePercent, setConfidencePercent] = useState("95");
  const [alpha, setAlpha] = useState("0.05");
  const [applied, setApplied] =
    useState<NonlinearModelComparisonParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);
  const customNamesA =
    equationA === "custom" ? customParameterNamesFromDraft(customParametersDraftA) : [];
  const customNamesB =
    equationB === "custom" ? customParameterNamesFromDraft(customParametersDraftB) : [];

  const resultQuery = useQuery({
    queryKey: ["nonlinear-model-comparison", tableId, revision, applied],
    queryFn: () => computeNonlinearModelComparison(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidence = Number(confidencePercent);
    if (!Number.isFinite(confidence) || confidence <= 0 || confidence >= 100) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alphaValue = Number(alpha);
    if (!Number.isFinite(alphaValue) || alphaValue <= 0 || alphaValue >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const constraintsA = parseNonlinearConstraintDrafts(
      equationA,
      draftsA,
      equationA === "custom" ? customNamesA : undefined,
    );
    if (constraintsA.error !== null) {
      setFormError(`Model A: ${constraintsA.error}`);
      return;
    }
    const constraintsB = parseNonlinearConstraintDrafts(
      equationB,
      draftsB,
      equationB === "custom" ? customNamesB : undefined,
    );
    if (constraintsB.error !== null) {
      setFormError(`Model B: ${constraintsB.error}`);
      return;
    }
    let customEquationA: CustomEquation | null = null;
    let initialValuesA: Record<string, number> | null = null;
    if (equationA === "custom") {
      const customA = buildCustomEquation(
        customExpressionA,
        customNamesA,
        initialA,
        constraintsA.fixed_values,
      );
      if (customA.error !== null) {
        setFormError(`Model A: ${customA.error}`);
        return;
      }
      customEquationA = customA.custom_equation;
      initialValuesA = customA.initial_values;
    } else {
      const startsA = parseNonlinearInitialValues(
        equationA,
        initialA,
        constraintsA.fixed_values,
      );
      if (startsA.error !== null) {
        setFormError(`Model A: ${startsA.error}`);
        return;
      }
      initialValuesA = startsA.initial_values;
    }
    let customEquationB: CustomEquation | null = null;
    let initialValuesB: Record<string, number> | null = null;
    if (equationB === "custom") {
      const customB = buildCustomEquation(
        customExpressionB,
        customNamesB,
        initialB,
        constraintsB.fixed_values,
      );
      if (customB.error !== null) {
        setFormError(`Model B: ${customB.error}`);
        return;
      }
      customEquationB = customB.custom_equation;
      initialValuesB = customB.initial_values;
    } else {
      const startsB = parseNonlinearInitialValues(
        equationB,
        initialB,
        constraintsB.fixed_values,
      );
      if (startsB.error !== null) {
        setFormError(`Model B: ${startsB.error}`);
        return;
      }
      initialValuesB = startsB.initial_values;
    }
    const parameterCountA =
      equationA === "custom" ? customNamesA.length : nonlinearParameterNames(equationA).length;
    const parameterCountB =
      equationB === "custom" ? customNamesB.length : nonlinearParameterNames(equationB).length;
    const fittedA = parameterCountA - Object.keys(constraintsA.fixed_values ?? {}).length;
    const fittedB = parameterCountB - Object.keys(constraintsB.fixed_values ?? {}).length;
    if (nested === "a_in_b" && fittedA >= fittedB) {
      setFormError(
        "Model A nested in model B requires model A to have fewer fitted parameters than model B.",
      );
      return;
    }
    if (nested === "b_in_a" && fittedB >= fittedA) {
      setFormError(
        "Model B nested in model A requires model B to have fewer fitted parameters than model A.",
      );
      return;
    }
    setFormError(null);
    setApplied({
      model_a: {
        equation: equationA,
        initial_values: initialValuesA,
        fixed_values: constraintsA.fixed_values,
        bounds: constraintsA.bounds,
        custom_equation: customEquationA,
      },
      model_b: {
        equation: equationB,
        initial_values: initialValuesB,
        fixed_values: constraintsB.fixed_values,
        bounds: constraintsB.bounds,
        custom_equation: customEquationB,
      },
      nested,
      weight_by: weightBy,
      confidence_level: confidence / 100,
      alpha: alphaValue,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Nonlinear model comparison</h2>
          <p className="muted">
            Fits two explicit nonlinear models to each Y column and compares
            them with AICc. Each model can be a built-in or user-defined
            equation; user-defined equations need initial values for every free
            parameter. An extra sum-of-squares F test is reported only when a
            nested relation is selected. Both models use the same rows, weights,
            confidence level, and alpha. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="nmc-algorithm">Nested test</label>
          <select
            id="nmc-algorithm"
            value={nested}
            onChange={(event) =>
              setNested(event.target.value as NonlinearNestedRelation)
            }
          >
            {NONLINEAR_NESTED_OPTIONS.map((option) => (
              <option key={option.key} value={option.key}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="nmc-weight">Weighting</label>
          <select
            id="nmc-weight"
            value={weightBy}
            onChange={(event) =>
              setWeightBy(event.target.value as NonlinearWeightBy)
            }
          >
            {NONLINEAR_WEIGHT_OPTIONS.map((option) => (
              <option key={option.key} value={option.key}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="nmc-confidence">Confidence level (%)</label>
          <input
            id="nmc-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={confidencePercent}
            onChange={(event) => setConfidencePercent(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="nmc-alpha">Alpha</label>
          <input
            id="nmc-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={alpha}
            onChange={(event) => setAlpha(event.target.value)}
          />
        </div>

        <div className="nonlinear-model-block">
          <div>
            <label htmlFor="nmc-equation-a">Model A equation</label>
            <select
              id="nmc-equation-a"
              value={equationA}
              onChange={(event) => {
                const next = event.target.value as NonlinearEquation;
                setEquationA(next);
                setDraftsA(emptyNonlinearConstraintDrafts(next));
                setInitialA({});
                setCustomExpressionA("");
                setCustomParametersDraftA("a, b");
              }}
            >
              {NONLINEAR_REGRESSION_EQUATION_OPTIONS.map((option) => (
                <option key={option.key} value={option.key}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          {equationA === "custom" && (
            <XyCustomEquationFields
              idPrefix="nmc-a"
              expression={customExpressionA}
              onExpressionChange={setCustomExpressionA}
              parametersDraft={customParametersDraftA}
              onParametersChange={setCustomParametersDraftA}
            />
          )}
          <NonlinearConstraintControls
            idPrefix="nmc-a"
            equation={equationA}
            drafts={draftsA}
            onChange={setDraftsA}
            initialValues={initialA}
            onInitialChange={setInitialA}
            parameterNames={equationA === "custom" ? customNamesA : undefined}
          />
        </div>

        <div className="nonlinear-model-block">
          <div>
            <label htmlFor="nmc-equation-b">Model B equation</label>
            <select
              id="nmc-equation-b"
              value={equationB}
              onChange={(event) => {
                const next = event.target.value as NonlinearEquation;
                setEquationB(next);
                setDraftsB(emptyNonlinearConstraintDrafts(next));
                setInitialB({});
                setCustomExpressionB("");
                setCustomParametersDraftB("a, b");
              }}
            >
              {NONLINEAR_REGRESSION_EQUATION_OPTIONS.map((option) => (
                <option key={option.key} value={option.key}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          {equationB === "custom" && (
            <XyCustomEquationFields
              idPrefix="nmc-b"
              expression={customExpressionB}
              onExpressionChange={setCustomExpressionB}
              parametersDraft={customParametersDraftB}
              onParametersChange={setCustomParametersDraftB}
            />
          )}
          <NonlinearConstraintControls
            idPrefix="nmc-b"
            equation={equationB}
            drafts={draftsB}
            onChange={setDraftsB}
            initialValues={initialB}
            onInitialChange={setInitialB}
            parameterNames={equationB === "custom" ? customNamesB : undefined}
          />
        </div>

        <div className="graph-form-actions">
          <button type="submit">Compare models</button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && (
        <p className="error">{errorMessage(resultQuery.error)}</p>
      )}
      {resultQuery.isLoading && <p>Computing model comparison…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="nonlinear-model-comparison"
            params={resultQuery.data.params}
          />
          <NonlinearModelComparisonResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
