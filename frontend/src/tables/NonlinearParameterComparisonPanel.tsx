import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNonlinearParameterComparison,
  type NonlinearEquation,
  type NonlinearParameterComparisonParams,
} from "../api/client";
import NonlinearConstraintControls from "./NonlinearConstraintControls";
import {
  NONLINEAR_REGRESSION_EQUATION_OPTIONS,
  emptyNonlinearConstraintDrafts,
  nonlinearParameterNames,
  parseNonlinearConstraintDrafts,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";
import NonlinearParameterComparisonResultView from "./NonlinearParameterComparisonResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";
import SavedCustomEquationSelect from "./SavedCustomEquationSelect";
import { customParameterNamesFromDraft, resolveModelStarts } from "./xyCustomEquation";
import XyCustomEquationFields from "./XyCustomEquationFields";

const DEFAULT_PARAMS: NonlinearParameterComparisonParams = {
  equation: "linear",
  parameter: "Slope",
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The parameter comparison could not be computed.";
}

export default function NonlinearParameterComparisonPanel({
  tableId,
  projectId,
  revision,
}: {
  tableId: number;
  projectId: number;
  revision: number;
}) {
  const [equation, setEquation] = useState<NonlinearEquation>("linear");
  const [parameter, setParameter] = useState("Slope");
  const [draft, setDraft] = useState({
    confidencePercent: "95",
    alpha: "0.05",
  });
  const [constraintDrafts, setConstraintDrafts] =
    useState<NonlinearConstraintDrafts>(() =>
      emptyNonlinearConstraintDrafts("linear"),
    );
  const [customExpression, setCustomExpression] = useState("");
  const [customParametersDraft, setCustomParametersDraft] = useState("a, b");
  const [initialValues, setInitialValues] = useState<Record<string, string>>({});
  const [applied, setApplied] =
    useState<NonlinearParameterComparisonParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);
  const customNames =
    equation === "custom" ? customParameterNamesFromDraft(customParametersDraft) : null;
  const parameters = customNames ?? nonlinearParameterNames(equation);

  const resultQuery = useQuery({
    queryKey: ["nonlinear-parameter-comparison", tableId, revision, applied],
    queryFn: () => computeNonlinearParameterComparison(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const constraints = parseNonlinearConstraintDrafts(
      equation,
      constraintDrafts,
      customNames ?? undefined,
    );
    if (constraints.error !== null) {
      setFormError(constraints.error);
      return;
    }
    const starts = resolveModelStarts(
      equation,
      customExpression,
      customNames ?? [],
      initialValues,
      constraints.fixed_values,
    );
    if (starts.error !== null) {
      setFormError(starts.error);
      return;
    }
    const fixedValues = constraints.fixed_values ?? {};
    const bounds = constraints.bounds ?? {};
    if (Object.prototype.hasOwnProperty.call(fixedValues, parameter)) {
      setFormError("The compared parameter cannot be fixed.");
      return;
    }
    setFormError(null);
    setApplied({
      equation,
      parameter,
      custom_equation: starts.custom_equation,
      initial_values: starts.initial_values,
      fixed_values: Object.keys(fixedValues).length > 0 ? fixedValues : null,
      bounds: Object.keys(bounds).length > 0 ? bounds : null,
      confidence_level: confidencePercent / 100,
      alpha,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Compare nonlinear parameter between datasets</h2>
          <p className="muted">
            Fits the same equation separately to two Y columns of an XY table and
            compares one free parameter with the Prism FAQ 1765 t test. The
            equation can be built in or user-defined; user-defined equations
            need initial values for every free parameter. Saved project equations
            can fill the expression and parameters. Difference is column A
            minus column B. The test assumes similar residual variance and sample
            sizes. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="np-compare-equation">Equation</label>
          <select
            id="np-compare-equation"
            value={equation}
            onChange={(event) => {
              const next = event.target.value as NonlinearEquation;
              setEquation(next);
              setParameter(next === "custom" ? "a" : nonlinearParameterNames(next)[0] ?? "");
              setConstraintDrafts(emptyNonlinearConstraintDrafts(next));
              setCustomExpression("");
              setCustomParametersDraft("a, b");
              setInitialValues({});
            }}
          >
            {NONLINEAR_REGRESSION_EQUATION_OPTIONS.map((option) => (
              <option key={option.key} value={option.key}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="np-compare-parameter">Parameter</label>
          <select
            id="np-compare-parameter"
            value={parameter}
            onChange={(event) => setParameter(event.target.value)}
          >
            {parameters.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="np-compare-confidence">Confidence level (%)</label>
          <input
            id="np-compare-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={draft.confidencePercent}
            onChange={(event) =>
              setDraft({ ...draft, confidencePercent: event.target.value })
            }
          />
        </div>
        <div>
          <label htmlFor="np-compare-alpha">Alpha</label>
          <input
            id="np-compare-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {equation === "custom" && (
        <>
          <SavedCustomEquationSelect
            projectId={projectId}
            idPrefix="np-compare"
            onSelect={(saved) => {
              setCustomExpression(saved.expression);
              setCustomParametersDraft(saved.parameters.join(", "));
              setConstraintDrafts({});
              setInitialValues({});
              setParameter((current) =>
                saved.parameters.includes(current)
                  ? current
                  : saved.parameters[0] ?? "",
              );
            }}
          />
          <XyCustomEquationFields
            idPrefix="np-compare"
            expression={customExpression}
            onExpressionChange={setCustomExpression}
            parametersDraft={customParametersDraft}
            onParametersChange={(next) => {
              setCustomParametersDraft(next);
              const names = customParameterNamesFromDraft(next);
              setParameter((current) =>
                names.includes(current) ? current : names[0] ?? "",
              );
            }}
          />
        </>
      )}

      <NonlinearConstraintControls
        idPrefix="np-compare"
        equation={equation}
        drafts={constraintDrafts}
        onChange={setConstraintDrafts}
        parameterNames={customNames ?? undefined}
        initialValues={equation === "custom" ? initialValues : undefined}
        onInitialChange={equation === "custom" ? setInitialValues : undefined}
      />

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing the comparison…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="nonlinear-parameter-comparison"
            params={resultQuery.data.params}
          />
          <NonlinearParameterComparisonResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
