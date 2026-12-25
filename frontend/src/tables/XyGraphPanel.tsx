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
  isValidHexColor,
  POINT_SHAPES,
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
  NONLINEAR_EQUATION_OPTIONS,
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

const DEFAULT_PARAMS: XyGraphParams = {
  graph_type: "scatter",
  confidence_level: 0.95,
  equation: null,
  initial_values: null,
  fixed_values: null,
  bounds: null,
  shared_parameters: null,
  interpolation_y: null,
  weight_by: "none",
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
  revision,
}: {
  tableId: number;
  revision: number;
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
      revision={revision}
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
  revision,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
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
  const [constraintDrafts, setConstraintDrafts] =
    useState<NonlinearConstraintDrafts>(() =>
      nonlinearConstraintDraftsFromParams(
        initialParams.equation ?? "one_phase_decay",
        initialParams,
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
    if (graphType === "nonlinear") {
      const constraints = parseNonlinearConstraintDrafts(equation, constraintDrafts);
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
      );
      shared = selectedShared.length > 0 ? selectedShared : null;
      const parsedInterpolation = parseInterpolationTargets(interpolationDraft);
      if (parsedInterpolation.error !== null) {
        setFormError(parsedInterpolation.error);
        return;
      }
      interpolation = parsedInterpolation.values;
    }
    const nextParams: XyGraphParams = {
      graph_type: graphType,
      confidence_level: confidenceLevel,
      equation: graphType === "nonlinear" ? equation : null,
      initial_values: graphType === "nonlinear" ? initialValues : null,
      fixed_values: fixedValues,
      bounds,
      shared_parameters: shared,
      interpolation_y: interpolation,
      weight_by: graphType === "nonlinear" ? weightBy : "none",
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
  const seriesItems = data?.series ?? [];
  const seriesDraftAt = (
    drafts: XySeriesStyleDraft[],
    index: number,
  ): XySeriesStyleDraft =>
    drafts.length === 0
      ? { color: styleDraft.color, point_shape: styleDraft.point_shape }
      : drafts[index % drafts.length];
  const updateSeriesDraft = (
    index: number,
    changes: Partial<XySeriesStyleDraft>,
  ) => {
    setSeriesStyleDrafts((current) => {
      const next = seriesItems.map((_, itemIndex) => ({
        ...seriesDraftAt(current, itemIndex),
      }));
      next[index] = { ...next[index], ...changes };
      return next;
    });
  };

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
            the fitted curve, confidence and prediction bands, and a residual plot below. Shared
            parameters fit all Y columns together and draw one band and residual
            panel per Y column. Multi-Y graphs accept optional per-series colors
            and point shapes in Y-column order. Optional target Y values mark
            interpolated X values with horizontal confidence interval bars. Fixed
            values and bounds are optional.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      <form onSubmit={applyParams}>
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
                  setConstraintDrafts(emptyNonlinearConstraintDrafts(next));
                  setSharedParameters([]);
                }}
              >
                {NONLINEAR_EQUATION_OPTIONS.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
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
            sharedParameters={sharedParameters}
            onSharedChange={setSharedParameters}
          />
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
        {seriesItems.length > 1 && (
          <fieldset className="graph-style-controls">
            <legend>Per-series style</legend>
            <p className="muted">
              Colors and point shapes apply in Y-column order. An empty list
              uses the shared style.
            </p>
            <div className="series-style-list">
              {seriesItems.map((series, index) => {
                const draft = seriesDraftAt(seriesStyleDrafts, index);
                const pickerValue = isValidHexColor(draft.color)
                  ? draft.color
                  : "#000000";
                return (
                  <div className="series-style-row" key={series.column_index}>
                    <span className="series-style-title">{series.title}</span>
                    <div className="color-input-row">
                      <input
                        type="color"
                        aria-label={`${series.title} color`}
                        value={pickerValue}
                        onChange={(event) =>
                          updateSeriesDraft(index, {
                            color: event.target.value,
                          })
                        }
                      />
                      <input
                        type="text"
                        aria-label={`${series.title} color hex value`}
                        value={draft.color}
                        maxLength={7}
                        spellCheck={false}
                        onChange={(event) =>
                          updateSeriesDraft(index, {
                            color: event.target.value,
                          })
                        }
                      />
                    </div>
                    <select
                      aria-label={`${series.title} point shape`}
                      value={draft.point_shape}
                      onChange={(event) =>
                        updateSeriesDraft(index, {
                          point_shape: event.target
                            .value as XySeriesStyleDraft["point_shape"],
                        })
                      }
                    >
                      {POINT_SHAPES.map((shape) => (
                        <option key={shape.value} value={shape.value}>
                          {shape.label}
                        </option>
                      ))}
                    </select>
                  </div>
                );
              })}
            </div>
            <div className="graph-style-actions">
              <button
                type="button"
                className="secondary"
                onClick={() => setSeriesStyleDrafts([])}
              >
                Reset to shared style
              </button>
            </div>
          </fieldset>
        )}
        <div className="graph-form-actions">
          <button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
        </div>
      </form>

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
              )}; confidence level ${formatPercent(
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
