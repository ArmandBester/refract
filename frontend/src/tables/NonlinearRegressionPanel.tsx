import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNonlinearRegression,
  type NonlinearCiMethod,
  type NonlinearEquation,
  type NonlinearRobustMethod,
  type NonlinearRegressionParams,
  type NonlinearWeightBy,
} from "../api/client";
import NonlinearConstraintControls from "./NonlinearConstraintControls";
import {
  NONLINEAR_REGRESSION_EQUATION_OPTIONS,
  NONLINEAR_WEIGHT_OPTIONS,
  emptyNonlinearConstraintDrafts,
  parseInterpolationTargets,
  parseNonlinearConstraintDrafts,
  parseNonlinearInitialValues,
  selectedNonlinearSharedParameters,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";
import NonlinearRegressionResultView from "./NonlinearRegressionResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";
import SavedCustomEquationSelect from "./SavedCustomEquationSelect";

const DEFAULT_PARAMS: NonlinearRegressionParams = {
  equation: "one_phase_decay",
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Nonlinear regression could not be computed.";
}

export default function NonlinearRegressionPanel({
  tableId,
  projectId,
  revision,
}: {
  tableId: number;
  projectId: number;
  revision: number;
}) {
  const [equation, setEquation] = useState<NonlinearEquation>(
    DEFAULT_PARAMS.equation,
  );
  const [draft, setDraft] = useState<{
    confidencePercent: string;
    alpha: string;
  }>({
    confidencePercent: "95",
    alpha: "0.05",
  });
  const [constraintDrafts, setConstraintDrafts] =
    useState<NonlinearConstraintDrafts>(() =>
      emptyNonlinearConstraintDrafts(DEFAULT_PARAMS.equation),
    );
  const [sharedParameters, setSharedParameters] = useState<string[]>([]);
  const [weightBy, setWeightBy] = useState<NonlinearWeightBy>("none");
  const [ciMethod, setCiMethod] = useState<NonlinearCiMethod>("wald");
  const [robustMethod, setRobustMethod] =
    useState<NonlinearRobustMethod>("none");
  const [routQDraft, setRoutQDraft] = useState("0.01");
  const [interpolationDraft, setInterpolationDraft] = useState("");
  const [customExpression, setCustomExpression] = useState("");
  const [customParametersDraft, setCustomParametersDraft] = useState("a, b");
  const [initialDraft, setInitialDraft] = useState<Record<string, string>>({});
  const [applied, setApplied] = useState<NonlinearRegressionParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);
  const customParameterNames = customParametersDraft
    .split(",")
    .map((name) => name.trim())
    .filter((name) => name !== "");

  const resultQuery = useQuery({
    queryKey: ["nonlinear-regression", tableId, revision, applied],
    queryFn: () => computeNonlinearRegression(tableId, applied),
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
    const isCustom = equation === "custom";
    const parameterNames = isCustom ? customParameterNames : undefined;
    if (isCustom) {
      if (customExpression.trim() === "") {
        setFormError("Enter an expression for the custom equation.");
        return;
      }
      if (customParameterNames.length === 0) {
        setFormError("Enter at least one parameter name for the custom equation.");
        return;
      }
    }
    const constraints = parseNonlinearConstraintDrafts(
      equation,
      constraintDrafts,
      parameterNames,
    );
    if (constraints.error !== null) {
      setFormError(constraints.error);
      return;
    }
    let initialValues: Record<string, number> | null = null;
    if (isCustom) {
      const initial = parseNonlinearInitialValues(
        equation,
        initialDraft,
        constraints.fixed_values,
        parameterNames,
      );
      if (initial.error !== null) {
        setFormError(initial.error);
        return;
      }
      const freeCount = customParameterNames.filter(
        (name) => !(constraints.fixed_values && name in constraints.fixed_values),
      ).length;
      if (freeCount > 0 && initial.initial_values === null) {
        setFormError(
          "Initial values are required for every free parameter of a custom equation.",
        );
        return;
      }
      initialValues = initial.initial_values ?? {};
    }
    const routQ = Number(routQDraft);
    if (!Number.isFinite(routQ) || routQ <= 0 || routQ >= 1) {
      setFormError("ROUT q must be between 0 and 1 (exclusive).");
      return;
    }
    const interpolation = parseInterpolationTargets(interpolationDraft);
    if (interpolation.error !== null) {
      setFormError(interpolation.error);
      return;
    }
    setFormError(null);
    const shared = selectedNonlinearSharedParameters(
      equation,
      sharedParameters,
      constraints.fixed_values,
      parameterNames,
    );
    setApplied({
      equation,
      custom_equation: isCustom
        ? { expression: customExpression.trim(), parameters: customParameterNames }
        : null,
      confidence_level: confidencePercent / 100,
      alpha,
      initial_values: isCustom ? initialValues : null,
      fixed_values: constraints.fixed_values,
      bounds: constraints.bounds,
      shared_parameters: shared.length > 0 ? shared : null,
      interpolation_y: interpolation.values,
      weight_by: weightBy,
      ci_method: ciMethod,
      robust_method: robustMethod,
      rout_q: routQ,
    });
  };
  const isCustom = equation === "custom";

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Nonlinear regression</h2>
          <p className="muted">
            Fits the selected equation to each Y column by least squares. A
            user-defined equation uses X, declared parameters, safe arithmetic and
            a small function list, with required initial values. Custom equations
            support fixed values, bounds, weighting, shared parameters, Wald or
            profile intervals, interpolation, and ROUT for separate unweighted
            fits. Shared parameters use one value
            across all Y columns. Saved project equations can fill the expression
            and parameters; initial values stay required. Optional target Y values
            solve the fitted curve for X inside the observed X range, with
            delta-method confidence intervals. Starting values come from the data unless the request gives
            them explicitly. Rows with missing or non-numeric X or Y are excluded and
            counted. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="nlr-equation">Equation</label>
          <select
            id="nlr-equation"
            value={equation}
            onChange={(event) => {
              const next = event.target.value as NonlinearEquation;
              setEquation(next);
              if (next === "custom") {
                setConstraintDrafts({});
                setInitialDraft({});
                setSharedParameters([]);
                setCiMethod("wald");
                setRobustMethod("none");
              } else {
                setConstraintDrafts(emptyNonlinearConstraintDrafts(next));
                setSharedParameters([]);
              }
            }}
          >
            {NONLINEAR_REGRESSION_EQUATION_OPTIONS.map((option) => (
              <option key={option.key} value={option.key}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        {isCustom && (
          <>
            <SavedCustomEquationSelect
              projectId={projectId}
              idPrefix="nlr"
              onSelect={(saved) => {
                setCustomExpression(saved.expression);
                setCustomParametersDraft(saved.parameters.join(", "));
                setConstraintDrafts({});
                setInitialDraft({});
                setSharedParameters([]);
              }}
            />
            <div>
              <label htmlFor="nlr-custom-expression">Custom expression (Y =)</label>
              <input
                id="nlr-custom-expression"
                type="text"
                placeholder="a + b * X"
                value={customExpression}
                onChange={(event) => setCustomExpression(event.target.value)}
              />
            </div>
            <div>
              <label htmlFor="nlr-custom-parameters">Parameters (comma separated)</label>
              <input
                id="nlr-custom-parameters"
                type="text"
                placeholder="a, b"
                value={customParametersDraft}
                onChange={(event) => setCustomParametersDraft(event.target.value)}
              />
            </div>
          </>
        )}
        <div>
          <label htmlFor="nlr-confidence">Confidence level (%)</label>
          <input
            id="nlr-confidence"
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
          <label htmlFor="nlr-alpha">Alpha</label>
          <input
            id="nlr-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="nlr-weight">Weighting</label>
          <select
            id="nlr-weight"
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
          <label htmlFor="nlr-ci-method">Parameter CI method</label>
          <select
            id="nlr-ci-method"
            value={ciMethod}
            onChange={(event) =>
              setCiMethod(event.target.value as NonlinearCiMethod)
            }
          >
            <option value="wald">Wald (symmetric)</option>
            <option value="profile">Profile likelihood</option>
          </select>
        </div>
        <div>
          <label htmlFor="nlr-robust-method">Robust fitting</label>
          <select
            id="nlr-robust-method"
            value={robustMethod}
            onChange={(event) =>
              setRobustMethod(event.target.value as NonlinearRobustMethod)
            }
          >
            <option value="none">Ordinary least squares (no ROUT)</option>
            <option value="rout">ROUT outlier test and refit</option>
          </select>
        </div>
        <div>
          <label htmlFor="nlr-rout-q">ROUT FDR q</label>
          <input
            id="nlr-rout-q"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={routQDraft}
            onChange={(event) => setRoutQDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="nlr-interpolation">Interpolation Y values</label>
          <input
            id="nlr-interpolation"
            type="text"
            placeholder="e.g. 5, 10"
            value={interpolationDraft}
            onChange={(event) => setInterpolationDraft(event.target.value)}
          />
        </div>
        <NonlinearConstraintControls
          idPrefix="nlr"
          equation={equation}
          drafts={constraintDrafts}
          onChange={setConstraintDrafts}
          parameterNames={isCustom ? customParameterNames : undefined}
          sharedParameters={sharedParameters}
          onSharedChange={setSharedParameters}
          initialValues={isCustom ? initialDraft : undefined}
          onInitialChange={isCustom ? setInitialDraft : undefined}
        />
        <div className="graph-form-actions">
          <button type="submit">Recalculate</button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing nonlinear regression…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="nonlinear-regression"
            params={resultQuery.data.params}
          />
          <NonlinearRegressionResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
