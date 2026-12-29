import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  clearNWayAnovaMeansGraphSettings,
  computeNWayAnovaMeansGraph,
  exportNWayAnovaMeansGraph,
  getNWayAnovaMeansGraphSettings,
  saveNWayAnovaMeansGraphSettings,
  type ColumnSpec,
  type GraphStyle,
  type NWayAnovaMeansGraphParams,
} from "../api/client";
import {
  confidencePercentDraft,
  DEFAULT_N_WAY_ANOVA_MEANS_STYLE,
  errorMessage,
  parseGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const SETTINGS_FALLBACK =
  "Saved N-way ANOVA adjusted-mean graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK =
  "The N-way ANOVA adjusted-mean graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK =
  "The N-way ANOVA adjusted-mean graph settings could not be reset to defaults.";

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function graphErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "N-way ANOVA adjusted-mean graph could not be computed.";
}

function marginOptions(factorCount: number): number[][] {
  const options: number[][] = [];
  for (let mask = 1; mask < 1 << factorCount; mask += 1) {
    const option: number[] = [];
    for (let position = 0; position < factorCount; position += 1) {
      if ((mask & (1 << position)) !== 0) option.push(position);
    }
    options.push(option);
  }
  return options.sort((left, right) => {
    if (left.length !== right.length) return left.length - right.length;
    for (let index = 0; index < left.length; index += 1) {
      if (left[index] !== right[index]) return left[index] - right[index];
    }
    return 0;
  });
}

function marginColumnKey(columnIndices: number[]): string {
  return [...columnIndices].sort((left, right) => left - right).join(",");
}

function marginKeyForOption(option: number[], factorIndices: number[]): string {
  return marginColumnKey(option.map((position) => factorIndices[position]));
}

function marginLabel(
  option: number[],
  columns: ColumnSpec[],
  factorIndices: number[],
): string {
  return option.map((position) => columnTitle(columns, factorIndices[position])).join(" x ");
}

function defaultParams(columns: ColumnSpec[]): NWayAnovaMeansGraphParams | null {
  if (columns.length < 3) return null;
  return {
    analysis: {
      response_column: 0,
      factor_columns: [1, 2],
      margins: [[0]],
      confidence_level: 0.95,
      weights: "proportional",
    },
    show_comparison_brackets: false,
    only_significant_brackets: true,
    alpha: 0.05,
    style: DEFAULT_N_WAY_ANOVA_MEANS_STYLE,
  };
}

export default function NAwayAnovaMeansGraphPanel({
  tableId,
  revision,
  columns,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
}) {
  const settingsQuery = useQuery({
    queryKey: ["n-way-anova-means-graph-settings", tableId],
    queryFn: () => getNWayAnovaMeansGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>N-way ANOVA adjusted-means graph</h2>
        <p className="muted">Loading adjusted-mean graph settings…</p>
      </section>
    );
  }

  const savedParams = settingsQuery.data?.saved ? settingsQuery.data.params : null;
  const initialParams = savedParams ?? defaultParams(columns);
  return (
    <NAwayAnovaMeansGraphPanelContent
      key={tableId}
      tableId={tableId}
      revision={revision}
      columns={columns}
      initialParams={initialParams}
      settingsLoadError={
        settingsQuery.isError ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK) : null
      }
    />
  );
}

function NAwayAnovaMeansGraphPanelContent({
  tableId,
  revision,
  columns,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
  initialParams: NWayAnovaMeansGraphParams | null;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const initialFactors = initialParams ? [...initialParams.analysis.factor_columns] : [];
  const [responseIndex, setResponseIndex] = useState(
    initialParams ? String(initialParams.analysis.response_column) : "",
  );
  const [factorIndices, setFactorIndices] = useState<number[]>(initialFactors);
  const [selectedMarginKey, setSelectedMarginKey] = useState(() =>
    initialParams && initialFactors.length > 0
      ? marginKeyForOption(initialParams.analysis.margins[0], initialFactors)
      : "",
  );
  const [confidenceDraft, setConfidenceDraft] = useState(
    initialParams ? confidencePercentDraft(initialParams.analysis.confidence_level) : "95",
  );
  const [showBracketsDraft, setShowBracketsDraft] = useState(
    initialParams?.show_comparison_brackets ?? false,
  );
  const [onlySignificantDraft, setOnlySignificantDraft] = useState(
    initialParams?.only_significant_brackets ?? true,
  );
  const [alphaDraft, setAlphaDraft] = useState(
    initialParams ? String(initialParams.alpha) : "0.05",
  );
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams?.style ?? DEFAULT_N_WAY_ANOVA_MEANS_STYLE),
  );
  const [applied, setApplied] = useState<NWayAnovaMeansGraphParams | null>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["n-way-anova-means-graph", tableId, revision, applied],
    queryFn: () => computeNWayAnovaMeansGraph(tableId, applied!),
    enabled: applied !== null,
  });
  const data = resultQuery.data;
  const responseColumn = responseIndex === "" ? null : Number(responseIndex);
  const options = factorIndices.length >= 2 ? marginOptions(factorIndices.length) : [];
  const marginOption =
    options.find(
      (option) => marginKeyForOption(option, factorIndices) === selectedMarginKey,
    ) ??
    options[0] ??
    null;
  const marginSelectValue = marginOption
    ? marginKeyForOption(marginOption, factorIndices)
    : "";

  const updateFactorIndices = (next: number[]) => {
    setFactorIndices(next);
    setSelectedMarginKey((current) => {
      if (!current) return current;
      const needed = current.split(",").map(Number);
      return needed.every((columnIndex) => next.includes(columnIndex)) ? current : "";
    });
  };

  const toggleFactor = (index: number) => {
    const next = factorIndices.includes(index)
      ? factorIndices.filter((value) => value !== index)
      : [...factorIndices, index];
    updateFactorIndices(next);
  };

  const moveFactor = (position: number, offset: number) => {
    const target = position + offset;
    if (target < 0 || target >= factorIndices.length) return;
    const next = [...factorIndices];
    [next[position], next[target]] = [next[target], next[position]];
    updateFactorIndices(next);
  };

  const changeResponse = (value: string) => {
    setResponseIndex(value);
    if (value === "") return;
    const response = Number(value);
    updateFactorIndices(factorIndices.filter((index) => index !== response));
  };

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    if (responseIndex === "") {
      setFormError("Choose a response column.");
      return;
    }
    if (factorIndices.length < 2 || factorIndices.length > 5) {
      setFormError("Choose between 2 and 5 factor columns.");
      return;
    }
    if (marginOption === null) {
      setFormError("Choose one margin to plot (a main effect or interaction).");
      return;
    }
    const confidencePercent = Number(confidenceDraft);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(alphaDraft);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: NWayAnovaMeansGraphParams = {
      analysis: {
        response_column: Number(responseIndex),
        factor_columns: factorIndices,
        margins: [marginOption],
        confidence_level: confidencePercent / 100,
        weights: "proportional",
      },
      show_comparison_brackets: showBracketsDraft,
      only_significant_brackets: onlySignificantDraft,
      alpha,
      style: parsedStyle.style as GraphStyle,
    };
    setSelectedMarginKey(marginKeyForOption(marginOption, factorIndices));
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveNWayAnovaMeansGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["n-way-anova-means-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const resetToDefaults = () => {
    setFormError(null);
    setSettingsError(null);
    setResettingSettings(true);
    void clearNWayAnovaMeansGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        const defaultFactors = defaults.analysis.factor_columns;
        setResponseIndex(String(defaults.analysis.response_column));
        setFactorIndices(defaultFactors);
        setSelectedMarginKey(
          marginKeyForOption(defaults.analysis.margins[0], defaultFactors),
        );
        setConfidenceDraft(confidencePercentDraft(defaults.analysis.confidence_level));
        setShowBracketsDraft(defaults.show_comparison_brackets);
        setOnlySignificantDraft(defaults.only_significant_brackets);
        setAlphaDraft(String(defaults.alpha));
        setStyleDraft(styleToDraft(defaults.style));
        setApplied(defaults);
        queryClient.setQueryData(["n-way-anova-means-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_N_WAY_ANOVA_MEANS_STYLE));
  };

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>N-way ANOVA adjusted-means graph</h2>
          <p className="muted">
            Built on the server from N-way ANOVA adjusted means for one chosen margin.
            Points show model-adjusted means with plain confidence intervals. Optional
            brackets use Holm-adjusted pairwise comparisons for the same margin; by
            default only significant comparisons are drawn.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="n-way-anova-means-graph-response">Response column</label>
            <select
              id="n-way-anova-means-graph-response"
              value={responseIndex}
              onChange={(event) => changeResponse(event.target.value)}
            >
              <option value="">Choose response…</option>
              {columns.map((_column, index) => (
                <option key={index} value={String(index)}>
                  {columnTitle(columns, index)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="n-way-anova-means-graph-confidence">
              Confidence level (%)
            </label>
            <input
              id="n-way-anova-means-graph-confidence"
              type="number"
              min="0.01"
              max="99.99"
              step="any"
              value={confidenceDraft}
              onChange={(event) => setConfidenceDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="n-way-anova-means-graph-margin">Margin to plot</label>
            <select
              id="n-way-anova-means-graph-margin"
              value={marginSelectValue}
              disabled={options.length === 0}
              onChange={(event) => setSelectedMarginKey(event.target.value)}
            >
              {options.length === 0 && <option value="">Choose two factors first</option>}
              {options.map((option) => {
                const key = marginKeyForOption(option, factorIndices);
                return (
                  <option key={key} value={key}>
                    {marginLabel(option, columns, factorIndices)}
                  </option>
                );
              })}
            </select>
          </div>
          <div>
            <span className="muted">Weights: proportional (fixed)</span>
          </div>
        </div>

        <fieldset className="logistic-columns">
          <legend>Factors</legend>
          {columns.map((_column, index) => {
            const disabled = responseColumn === index;
            const atLimit = factorIndices.length >= 5 && !factorIndices.includes(index);
            return (
              <label key={index} className="checkbox-row">
                <input
                  type="checkbox"
                  checked={factorIndices.includes(index)}
                  disabled={disabled || atLimit}
                  onChange={() => toggleFactor(index)}
                />
                {columnTitle(columns, index)}
                {disabled && <span className="muted"> (response)</span>}
              </label>
            );
          })}
          {columns.length === 0 && <p className="muted">Add columns to the table first.</p>}
        </fieldset>

        {factorIndices.length > 0 && (
          <fieldset className="logistic-reference-levels">
            <legend>Factor order</legend>
            <p className="muted">
              Margins use this factor order. Use the buttons to reorder factors.
            </p>
            {factorIndices.map((index, position) => (
              <div key={index} className="row">
                <span>
                  {position + 1}. {columnTitle(columns, index)}
                </span>
                <button
                  type="button"
                  disabled={position === 0}
                  onClick={() => moveFactor(position, -1)}
                >
                  Move earlier
                </button>
                <button
                  type="button"
                  disabled={position === factorIndices.length - 1}
                  onClick={() => moveFactor(position, 1)}
                >
                  Move later
                </button>
              </div>
            ))}
          </fieldset>
        )}

        <fieldset className="logistic-reference-levels">
          <legend>Comparison brackets</legend>
          <div className="table-form-row descriptive-controls">
            <div>
              <label htmlFor="n-way-anova-means-graph-brackets" className="inline-check">
                <input
                  id="n-way-anova-means-graph-brackets"
                  type="checkbox"
                  checked={showBracketsDraft}
                  onChange={(event) => setShowBracketsDraft(event.target.checked)}
                />{" "}
                Show comparison brackets
              </label>
            </div>
            <div>
              <label
                htmlFor="n-way-anova-means-graph-only-significant"
                className="inline-check"
              >
                <input
                  id="n-way-anova-means-graph-only-significant"
                  type="checkbox"
                  checked={onlySignificantDraft}
                  disabled={!showBracketsDraft}
                  onChange={(event) => setOnlySignificantDraft(event.target.checked)}
                />{" "}
                Only significant comparisons
              </label>
            </div>
            <div>
              <label htmlFor="n-way-anova-means-graph-alpha">Alpha</label>
              <input
                id="n-way-anova-means-graph-alpha"
                type="number"
                min="0.0001"
                max="0.9999"
                step="any"
                value={alphaDraft}
                disabled={!showBracketsDraft}
                onChange={(event) => setAlphaDraft(event.target.value)}
              />
            </div>
          </div>
          <p className="muted">
            Brackets come from all-pairs Holm-adjusted comparisons of the plotted
            margin. Labels are stars at the chosen alpha, or ns when all comparisons
            are shown.
          </p>
        </fieldset>

        <GraphStyleControls
          idPrefix="n-way-anova-means-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls
          xTitleLabel="Category axis title"
          yTitleLabel="Mean axis title"
        />

        <div className="graph-form-actions graph-export-actions">
          <button type="submit" disabled={savingSettings || resettingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
          <button
            type="button"
            className="secondary"
            disabled={savingSettings || resettingSettings}
            onClick={resetToDefaults}
          >
            {resettingSettings ? "Resetting…" : "Reset to defaults"}
          </button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{graphErrorMessage(resultQuery.error)}</p>}
      {applied !== null && resultQuery.isLoading && (
        <p>Generating N-way ANOVA adjusted-means graph…</p>
      )}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: response {data.response_title}; factor order:{" "}
            {data.factors.map((factor) => factor.column).join(" → ") || "—"}; margin:{" "}
            {data.margin_source || "—"}; confidence level{" "}
            {Number((data.params.analysis.confidence_level * 100).toPrecision(6))}%;
            weights {data.params.analysis.weights}; comparison brackets{" "}
            {data.params.show_comparison_brackets
              ? `on (${data.params.only_significant_brackets ? "significant only" : "all comparisons"}, Holm-adjusted, alpha ${data.params.alpha})`
              : "off"}
            ; brackets drawn: {data.brackets.length}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportNWayAnovaMeansGraph(tableId, data.params, params)}
          />
          {data.notes.length > 0 && (
            <ul className="descriptive-notes">
              {data.notes.map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
