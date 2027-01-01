import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeXyGraph,
  exportXyGraph,
  getXyGraphSettings,
  saveXyGraphSettings,
  type NonlinearEquation,
  type NonlinearWeightBy,
  type XyGraphParams,
  type XyGraphType,
} from "../api/client";
import {
  collectGraphNotes,
  confidencePercentDraft,
  DEFAULT_XY_STYLE,
  errorMessage,
  formatPercent,
  type GraphStyleDraft,
  type XySeriesStyleDraft,
  parseXyGraphStyleDraft,
  parseXySeriesStyleDrafts,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import NonlinearConstraintControls from "./NonlinearConstraintControls";
import {
  NONLINEAR_REGRESSION_EQUATION_OPTIONS,
  NONLINEAR_WEIGHT_OPTIONS,
  emptyNonlinearConstraintDrafts,
  interpolationTargetsDraft,
  nonlinearConstraintDraftsFromParams,
  nonlinearConstraintSummary,
  nonlinearEquationLabel,
  nonlinearInterpolationSummary,
  nonlinearSharedSummary,
  nonlinearWeightSummary,
  parseInterpolationTargets,
  parseNonlinearConstraintDrafts,
  selectedNonlinearSharedParameters,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";
import PlotlyChart from "./PlotlyChart";
import SavedCustomEquationSelect from "./SavedCustomEquationSelect";
import {
  buildCustomEquation,
  customParameterNamesFromDraft,
  initialValueDrafts,
} from "./xyCustomEquation";
import XyCustomEquationFields from "./XyCustomEquationFields";
import XySeriesStyleControls from "./XySeriesStyleControls";

const DEFAULT_PARAMS: XyGraphParams = {
  graph_type: "scatter",
  confidence_level: 0.95,
  equation: null,
  custom_equation: null,
  initial_values: null,
  fixed_values: null,
  bounds: null,
  shared_parameters: null,
  interpolation_y: null,
  weight_by: "none",
  refit_omitted_indices: [],
  style: DEFAULT_XY_STYLE,
};

const SETTINGS_FALLBACK = "Saved graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The graph settings could not be saved.";

function graphTypeLabel(graphType: XyGraphType): string {
  if (graphType === "line") return "line graph";
  if (graphType === "regression") return "regression graph";
  if (graphType === "nonlinear") return "nonlinear curve";
  return "scatter plot";
}

export default function XyGraphPanel({
  tableId,
  projectId,
  revision,
  readOnly,
}: {
  tableId: number;
  projectId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["xy-graph-settings", tableId],
    queryFn: () => getXyGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>XY graph</h2>
        <p className="muted">Loading graph settings…</p>
      </section>
    );
  }

  return (
    <XyGraphPanelContent
      key={tableId}
      tableId={tableId}
      projectId={projectId}
      revision={revision}
      readOnly={readOnly}
      initialParams={settingsQuery.data?.params ?? DEFAULT_PARAMS}
      settingsLoadError={
        settingsQuery.isError
          ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK)
          : null
      }
    />
  );
}

function XyGraphPanelContent({
  tableId,
  projectId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  projectId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: XyGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [graphType, setGraphType] = useState<XyGraphType>(
    initialParams.graph_type,
  );
  const [equation, setEquation] = useState<NonlinearEquation>(
    initialParams.equation ?? "one_phase_decay",
  );
  const [initialValues, setInitialValues] = useState<Record<string, number> | null>(
    initialParams.initial_values ?? null,
  );
  const [customExpression, setCustomExpression] = useState(
    initialParams.custom_equation?.expression ?? "",
  );
  const [customParametersDraft, setCustomParametersDraft] = useState(
    initialParams.custom_equation?.parameters.join(", ") ?? "a, b",
  );
  const [initialDraft, setInitialDraft] = useState<Record<string, string>>(() =>
    initialValueDrafts(initialParams.initial_values),
  );
  const [constraintDrafts, setConstraintDrafts] =
    useState<NonlinearConstraintDrafts>(() =>
      nonlinearConstraintDraftsFromParams(
        initialParams.equation ?? "one_phase_decay",
        initialParams,
        initialParams.custom_equation?.parameters,
      ),
    );
  const [sharedParameters, setSharedParameters] = useState<string[]>(
    initialParams.shared_parameters ?? [],
  );
  const [weightBy, setWeightBy] = useState<NonlinearWeightBy>(
    initialParams.weight_by ?? "none",
  );
  const [interpolationDraft, setInterpolationDraft] = useState(() =>
    interpolationTargetsDraft(initialParams.interpolation_y),
  );
  const [refitOmittedIndices, setRefitOmittedIndices] = useState(
    (initialParams.refit_omitted_indices ?? []).join(", "),
  );
  const [applied, setApplied] = useState<XyGraphParams>(initialParams);
  const [confidenceDraft, setConfidenceDraft] = useState(() =>
    confidencePercentDraft(initialParams.confidence_level),
  );
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [seriesStyleDrafts, setSeriesStyleDrafts] = useState<
    XySeriesStyleDraft[]
  >(() =>
    (initialParams.style.series_styles ?? []).map((seriesStyle) => ({
      color: seriesStyle.color,
      point_shape: seriesStyle.point_shape,
    })),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const isCustom = equation === "custom";
  const customParameterNames = customParameterNamesFromDraft(
    customParametersDraft,
  );

  const resultQuery = useQuery({
    queryKey: ["xy-graph", tableId, revision, applied],
    queryFn: () => computeXyGraph(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const parsedStyle = parseXyGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const parsedSeriesStyles = parseXySeriesStyleDrafts(seriesStyleDrafts);
    if (parsedSeriesStyles.error !== null) {
      setFormError(parsedSeriesStyles.error);
      return;
    }
    let confidenceLevel = applied.confidence_level;
    if (graphType === "regression" || graphType === "nonlinear") {
      const confidencePercent = Number(confidenceDraft);
      if (
        !Number.isFinite(confidencePercent) ||
        confidencePercent <= 0 ||
        confidencePercent >= 100
      ) {
        setFormError("Confidence level must be between 0 and 100 (exclusive).");
        return;
      }
      confidenceLevel = confidencePercent / 100;
    }
    let fixedValues: Record<string, number> | null = null;
    let bounds: XyGraphParams["bounds"] = null;
    let shared: string[] | null = null;
    let interpolation: number[] | null = null;
    let customEquation: XyGraphParams["custom_equation"] = null;
    let initialValuesForParams = initialValues;
    const customGraph = graphType === "nonlinear" && isCustom;
    if (graphType === "nonlinear") {
      const constraints = parseNonlinearConstraintDrafts(
        equation,
        constraintDrafts,
        isCustom ? customParameterNames : undefined,
      );
      if (constraints.error !== null) {
        setFormError(constraints.error);
        return;
      }
      fixedValues = constraints.fixed_values;
      bounds = constraints.bounds;
      const selectedShared = selectedNonlinearSharedParameters(
        equation,
        sharedParameters,
        constraints.fixed_values,
        isCustom ? customParameterNames : undefined,
      );
      shared = selectedShared.length > 0 ? selectedShared : null;
      const parsedInterpolation = parseInterpolationTargets(interpolationDraft);
      if (parsedInterpolation.error !== null) {
        setFormError(parsedInterpolation.error);
        return;
      }
      interpolation = parsedInterpolation.values;
      if (customGraph) {
        const custom = buildCustomEquation(
          customExpression,
          customParameterNames,
          initialDraft,
          constraints.fixed_values,
        );
        if (custom.error !== null) {
          setFormError(custom.error);
          return;
        }
        customEquation = custom.custom_equation;
        initialValuesForParams = custom.initial_values;
      }
    }
    const refitOmittedIndicesParsed = refitOmittedIndices
      .split(",")
      .map((value) => Number(value.trim()))
      .filter((value) => Number.isFinite(value));
    if (
      refitOmittedIndicesParsed.some(
        (value) => !Number.isInteger(value) || value < 1,
      )
    ) {
      setFormError("Omitted point indices must be positive whole numbers.");
      return;
    }
    const nextParams: XyGraphParams = {
      graph_type: graphType,
      confidence_level: confidenceLevel,
      equation: graphType === "nonlinear" ? equation : null,
      custom_equation: customEquation,
      initial_values: graphType === "nonlinear" ? initialValuesForParams : null,
      fixed_values: fixedValues,
      bounds,
      shared_parameters: shared,
      interpolation_y: interpolation,
      weight_by: graphType === "nonlinear" ? weightBy : "none",
      refit_omitted_indices:
        graphType === "regression" ? refitOmittedIndicesParsed : [],
      style: {
        ...parsedStyle.style,
        series_styles: parsedSeriesStyles.styles,
      },
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveXyGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["xy-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const data = resultQuery.data;
  const notes = data ? collectGraphNotes(data.notes, data.series) : [];
  const constraintSummary = data
    ? nonlinearConstraintSummary(data.params.fixed_values, data.params.bounds)
    : "";
  const sharedSummary = nonlinearSharedSummary(
    data?.params.shared_parameters,
  );
  const interpolationSummary = nonlinearInterpolationSummary(
    data?.params.interpolation_y,
  );
  const weightSummary = nonlinearWeightSummary(data?.params.weight_by);
  const customEquationSummary = data?.params.custom_equation
    ? `Y = ${data.params.custom_equation.expression}`
    : "";
  const seriesItems = data?.series ?? [];

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>XY graph</h2>
          <p className="muted">
            Built on the server from the saved table as a Plotly figure. Points keep
            table row order; rows with missing or non-numeric X or Y are skipped, and
            line graphs break at those rows. Regression graphs need one Y column and
            show the fitted line, confidence and prediction bands, a standardized
            residual plot, and a Cook's distance plot with threshold lines.
            Nonlinear curves use one selected equation and draw observed points,
            the fitted curve, confidence and prediction bands, and a residual plot below.
            A user-defined equation uses X, declared parameters, safe arithmetic, and a
            small function list, with required initial values. A saved project equation
            can fill the expression and parameters; initial values stay required. It fits one Y column, or
            multiple Y columns when shared parameters are selected, and supports
            interpolation. Shared parameters fit all Y columns together and draw one band
            and residual panel per Y column. Multi-Y graphs accept optional per-series colors
            and point shapes in Y-column order.
            Optional target Y values mark interpolated X values with horizontal confidence
            interval bars. Fixed values and bounds are optional.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="xy-graph-type">Graph type</label>
            <select
              id="xy-graph-type"
              value={graphType}
              onChange={(event) => setGraphType(event.target.value as XyGraphType)}
            >
              <option value="scatter">Scatter plot</option>
              <option value="line">Line graph</option>
              <option value="regression">Regression graph</option>
              <option value="nonlinear">Nonlinear curve</option>
            </select>
          </div>
          {graphType === "nonlinear" && (
            <div>
              <label htmlFor="xy-weight">Weighting</label>
              <select
                id="xy-weight"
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
          )}
          {graphType === "nonlinear" && (
            <div>
              <label htmlFor="xy-interpolation">Interpolation Y values</label>
              <input
                id="xy-interpolation"
                type="text"
                placeholder="e.g. 5, 10"
                value={interpolationDraft}
                onChange={(event) => setInterpolationDraft(event.target.value)}
              />
            </div>
          )}
          {graphType === "nonlinear" && (
            <div>
              <label htmlFor="xy-equation">Equation</label>
              <select
                id="xy-equation"
                value={equation}
                onChange={(event) => {
                  const next = event.target.value as NonlinearEquation;
                  setEquation(next);
                  setInitialValues(null);
                  setInitialDraft({});
                  setConstraintDrafts(
                    next === "custom"
                      ? {}
                      : emptyNonlinearConstraintDrafts(next),
                  );
                  setSharedParameters([]);
                }}
              >
                {NONLINEAR_REGRESSION_EQUATION_OPTIONS.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          )}
          {graphType === "nonlinear" && isCustom && (
            <>
              <SavedCustomEquationSelect
                projectId={projectId}
                idPrefix="xy-graph"
                onSelect={(saved) => {
                  setCustomExpression(saved.expression);
                  setCustomParametersDraft(saved.parameters.join(", "));
                  setInitialValues(null);
                  setInitialDraft({});
                  setConstraintDrafts({});
                  setSharedParameters([]);
                }}
              />
              <XyCustomEquationFields
                expression={customExpression}
                onExpressionChange={setCustomExpression}
                parametersDraft={customParametersDraft}
                onParametersChange={setCustomParametersDraft}
              />
            </>
          )}
          {(graphType === "regression" || graphType === "nonlinear") && (
            <div>
              <label htmlFor="xy-confidence">Confidence level (%)</label>
              <input
                id="xy-confidence"
                type="number"
                min="0.01"
                max="99.99"
                step="any"
                value={confidenceDraft}
                onChange={(event) => setConfidenceDraft(event.target.value)}
              />
            </div>
          )}
        </div>
        {graphType === "nonlinear" && (
          <NonlinearConstraintControls
            idPrefix="xy-graph"
            equation={equation}
            drafts={constraintDrafts}
            onChange={setConstraintDrafts}
            parameterNames={isCustom ? customParameterNames : undefined}
            sharedParameters={sharedParameters}
            onSharedChange={setSharedParameters}
            initialValues={isCustom ? initialDraft : undefined}
            onInitialChange={isCustom ? setInitialDraft : undefined}
          />
        )}
        {graphType === "regression" && (
          <div className="table-form-row descriptive-controls">
            <div>
              <label htmlFor="xy-refit-omitted-indices">
                Points to omit (comma-separated indices, optional)
              </label>
              <input
                id="xy-refit-omitted-indices"
                type="text"
                placeholder="e.g. 3, 7"
                value={refitOmittedIndices}
                onChange={(event) =>
                  setRefitOmittedIndices(event.target.value)
                }
              />
              <button
                type="button"
                disabled={
                  (data?.refit_flagged_indices ?? []).length === 0
                }
                onClick={() =>
                  setRefitOmittedIndices(
                    (data?.refit_flagged_indices ?? []).join(", "),
                  )
                }
              >
                Use flagged points
              </button>
            </div>
          </div>
        )}
        <GraphStyleControls
          idPrefix="xy-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => {
            setStyleDraft(styleToDraft(DEFAULT_XY_STYLE));
            setSeriesStyleDrafts([]);
          }}
          showPointControls
          showLineWidth
        />
        <XySeriesStyleControls
          seriesItems={seriesItems}
          styleDraft={styleDraft}
          drafts={seriesStyleDrafts}
          onChange={setSeriesStyleDrafts}
        />
        <div className="graph-form-actions">
          <button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
        </div>
      </form>)}

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: {graphTypeLabel(data.params.graph_type)} for X column{" "}
            {data.x_column_title}; row order preserved.
            {data.params.graph_type === "regression" &&
              ` Confidence level ${formatPercent(data.params.confidence_level)} for bands; diagnostic plots with threshold lines below.`}
            {data.params.graph_type === "nonlinear" &&
              ` Equation: ${nonlinearEquationLabel(
                data.params.equation ?? "linear",
              )}${
                customEquationSummary ? ` (${customEquationSummary})` : ""
              }; confidence level ${formatPercent(
                data.params.confidence_level,
              )} for bands; residual plots with threshold lines below.${
                sharedSummary ? ` ${sharedSummary}.` : ""
              }${constraintSummary ? ` ${constraintSummary}.` : ""}${
                interpolationSummary ? ` ${interpolationSummary}.` : ""
              }${weightSummary ? ` ${weightSummary}.` : ""}`}
            {data.params.style.series_styles.length > 0 &&
              " Per-series colors and point shapes apply in Y-column order."}
          </p>
          {data.figure.data.length > 0 && (
            <>
              <PlotlyChart figure={data.figure} />
              <GraphExportControls
                tableId={tableId}
                onExport={(params) => exportXyGraph(tableId, data.params, params)}
              />
            </>
          )}
          {data.refit_comparisons.length > 0 && (
            <div className="bubble-trend-refit-comparison">
              <h4>Refit comparison</h4>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Omitted points</th>
                    <th>Original slope</th>
                    <th>Refit slope</th>
                    <th>Original intercept</th>
                    <th>Refit intercept</th>
                    <th>Original R²</th>
                    <th>Refit R²</th>
                    <th>Original n</th>
                    <th>Refit n</th>
                  </tr>
                </thead>
                <tbody>
                  {data.refit_comparisons.map((comparison, index) => (
                    <tr key={index}>
                      <td>{comparison.omitted_indices.join(", ") || "—"}</td>
                      <td>{comparison.original.slope?.toFixed(4) ?? "—"}</td>
                      <td>{comparison.refit.slope?.toFixed(4) ?? "—"}</td>
                      <td>{comparison.original.intercept?.toFixed(4) ?? "—"}</td>
                      <td>{comparison.refit.intercept?.toFixed(4) ?? "—"}</td>
                      <td>{comparison.original.r_squared?.toFixed(4) ?? "—"}</td>
                      <td>{comparison.refit.r_squared?.toFixed(4) ?? "—"}</td>
                      <td>{comparison.original.point_count}</td>
                      <td>{comparison.refit.point_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {notes.length > 0 && (
            <ul className="descriptive-notes">
              {notes.map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
