import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeGlobalNonlinearModelComparison,
  type GlobalNonlinearModelComparisonParams,
  type NonlinearEquation,
  type NonlinearNestedRelation,
  type NonlinearWeightBy,
} from "../api/client";
import GlobalNonlinearModelComparisonResultView from "./GlobalNonlinearModelComparisonResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";
import SavedCustomEquationSelect from "./SavedCustomEquationSelect";
import NonlinearConstraintControls from "./NonlinearConstraintControls";
import {
  NONLINEAR_NESTED_OPTIONS,
  NONLINEAR_REGRESSION_EQUATION_OPTIONS,
  NONLINEAR_WEIGHT_OPTIONS,
  emptyNonlinearConstraintDrafts,
  nonlinearParameterNames,
  parseNonlinearConstraintDrafts,
  selectedNonlinearSharedParameters,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";
import { customParameterNamesFromDraft, resolveModelStarts } from "./xyCustomEquation";
import XyCustomEquationFields from "./XyCustomEquationFields";

const DEFAULT_PARAMS: GlobalNonlinearModelComparisonParams = {
  model_a: {
    equation: "one_phase_decay",
    shared_parameters: ["Plateau"],
  },
  model_b: {
    equation: "linear",
    shared_parameters: ["Slope"],
  },
  nested: "none",
  weight_by: "none",
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Global nonlinear model comparison could not be computed.";
}

function fittedCount(
  equation: NonlinearEquation,
  customNames: string[],
  shared: string[],
  fixedValues: Record<string, number> | null,
  yCount: number,
): number {
  const total =
    equation === "custom" ? customNames.length : nonlinearParameterNames(equation).length;
  const fixed = Object.keys(fixedValues ?? {}).length;
  const free = total - fixed;
  const sharedCount = shared.length;
  return sharedCount + (free - sharedCount) * yCount;
}

export default function GlobalNonlinearModelComparisonPanel({
  tableId,
  projectId,
  revision,
  yCount,
}: {
  tableId: number;
  projectId: number;
  revision: number;
  yCount: number;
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
  const [sharedA, setSharedA] = useState<string[]>(
    DEFAULT_PARAMS.model_a.shared_parameters,
  );
  const [sharedB, setSharedB] = useState<string[]>(
    DEFAULT_PARAMS.model_b.shared_parameters,
  );
  const [nested, setNested] = useState<NonlinearNestedRelation>(
    DEFAULT_PARAMS.nested,
  );
  const [weightBy, setWeightBy] = useState<NonlinearWeightBy>(
    DEFAULT_PARAMS.weight_by,
  );
  const [confidencePercent, setConfidencePercent] = useState("95");
  const [alpha, setAlpha] = useState("0.05");
  const [applied, setApplied] =
    useState<GlobalNonlinearModelComparisonParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);
  const customNamesA =
    equationA === "custom" ? customParameterNamesFromDraft(customParametersDraftA) : null;
  const customNamesB =
    equationB === "custom" ? customParameterNamesFromDraft(customParametersDraftB) : null;

  const resultQuery = useQuery({
    queryKey: ["global-nonlinear-model-comparison", tableId, revision, applied],
    queryFn: () => computeGlobalNonlinearModelComparison(tableId, applied),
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
      customNamesA ?? undefined,
    );
    if (constraintsA.error !== null) {
      setFormError(`Model A: ${constraintsA.error}`);
      return;
    }
    const constraintsB = parseNonlinearConstraintDrafts(
      equationB,
      draftsB,
      customNamesB ?? undefined,
    );
    if (constraintsB.error !== null) {
      setFormError(`Model B: ${constraintsB.error}`);
      return;
    }
    const startsA = resolveModelStarts(
      equationA,
      customExpressionA,
      customNamesA ?? [],
      initialA,
      constraintsA.fixed_values,
    );
    if (startsA.error !== null) {
      setFormError(`Model A: ${startsA.error}`);
      return;
    }
    const startsB = resolveModelStarts(
      equationB,
      customExpressionB,
      customNamesB ?? [],
      initialB,
      constraintsB.fixed_values,
    );
    if (startsB.error !== null) {
      setFormError(`Model B: ${startsB.error}`);
      return;
    }
    const sharedListA = selectedNonlinearSharedParameters(
      equationA,
      sharedA,
      constraintsA.fixed_values,
      customNamesA ?? undefined,
    );
    const sharedListB = selectedNonlinearSharedParameters(
      equationB,
      sharedB,
      constraintsB.fixed_values,
      customNamesB ?? undefined,
    );
    const fittedA = fittedCount(
      equationA,
      customNamesA ?? [],
      sharedListA,
      constraintsA.fixed_values,
      yCount,
    );
    const fittedB = fittedCount(
      equationB,
      customNamesB ?? [],
      sharedListB,
      constraintsB.fixed_values,
      yCount,
    );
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
        shared_parameters: sharedListA,
        initial_values: startsA.initial_values,
        fixed_values: constraintsA.fixed_values,
        bounds: constraintsA.bounds,
        custom_equation: startsA.custom_equation,
      },
      model_b: {
        equation: equationB,
        shared_parameters: sharedListB,
        initial_values: startsB.initial_values,
        fixed_values: constraintsB.fixed_values,
        bounds: constraintsB.bounds,
        custom_equation: startsB.custom_equation,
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
          <h2>Global nonlinear model comparison</h2>
          <p className="muted">
            Fits two explicit nonlinear models with shared parameters across all
            Y columns and compares them with AICc. Each model can be built in or
            user-defined; user-defined equations need initial values for every
            free parameter. Saved project equations can fill either model. Each
            model selects the parameters shared across
            columns; the other free parameters are fitted per column. Both
            models use the same rows, weights, confidence level, and alpha.
            Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="gnmc-nested">Nested test</label>
          <select
            id="gnmc-nested"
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
          <label htmlFor="gnmc-weight">Weighting</label>
          <select
            id="gnmc-weight"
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
          <label htmlFor="gnmc-confidence">Confidence level (%)</label>
          <input
            id="gnmc-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={confidencePercent}
            onChange={(event) => setConfidencePercent(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="gnmc-alpha">Alpha</label>
          <input
            id="gnmc-alpha"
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
            <label htmlFor="gnmc-equation-a">Model A equation</label>
            <select
              id="gnmc-equation-a"
              value={equationA}
              onChange={(event) => {
                const next = event.target.value as NonlinearEquation;
                setEquationA(next);
                setDraftsA(emptyNonlinearConstraintDrafts(next));
                setInitialA({});
                setSharedA([]);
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
            <>
              <SavedCustomEquationSelect
                projectId={projectId}
                idPrefix="gnmc-a"
                onSelect={(saved) => {
                  setCustomExpressionA(saved.expression);
                  setCustomParametersDraftA(saved.parameters.join(", "));
                  setDraftsA({});
                  setInitialA({});
                  setSharedA([]);
                }}
              />
              <XyCustomEquationFields
                idPrefix="gnmc-a"
                expression={customExpressionA}
                onExpressionChange={setCustomExpressionA}
                parametersDraft={customParametersDraftA}
                onParametersChange={setCustomParametersDraftA}
              />
            </>
          )}
          <NonlinearConstraintControls
            idPrefix="gnmc-a"
            equation={equationA}
            drafts={draftsA}
            onChange={setDraftsA}
            sharedParameters={sharedA}
            onSharedChange={setSharedA}
            initialValues={initialA}
            onInitialChange={setInitialA}
            parameterNames={customNamesA ?? undefined}
          />
        </div>

        <div className="nonlinear-model-block">
          <div>
            <label htmlFor="gnmc-equation-b">Model B equation</label>
            <select
              id="gnmc-equation-b"
              value={equationB}
              onChange={(event) => {
                const next = event.target.value as NonlinearEquation;
                setEquationB(next);
                setDraftsB(emptyNonlinearConstraintDrafts(next));
                setInitialB({});
                setSharedB([]);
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
            <>
              <SavedCustomEquationSelect
                projectId={projectId}
                idPrefix="gnmc-b"
                onSelect={(saved) => {
                  setCustomExpressionB(saved.expression);
                  setCustomParametersDraftB(saved.parameters.join(", "));
                  setDraftsB({});
                  setInitialB({});
                  setSharedB([]);
                }}
              />
              <XyCustomEquationFields
                idPrefix="gnmc-b"
                expression={customExpressionB}
                onExpressionChange={setCustomExpressionB}
                parametersDraft={customParametersDraftB}
                onParametersChange={setCustomParametersDraftB}
              />
            </>
          )}
          <NonlinearConstraintControls
            idPrefix="gnmc-b"
            equation={equationB}
            drafts={draftsB}
            onChange={setDraftsB}
            sharedParameters={sharedB}
            onSharedChange={setSharedB}
            initialValues={initialB}
            onInitialChange={setInitialB}
            parameterNames={customNamesB ?? undefined}
          />
        </div>

        <div className="graph-form-actions">
          <button type="submit">Compare global models</button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && (
        <p className="error">{errorMessage(resultQuery.error)}</p>
      )}
      {resultQuery.isLoading && <p>Computing global model comparison…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="global-nonlinear-model-comparison"
            params={resultQuery.data.params}
          />
          <GlobalNonlinearModelComparisonResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
