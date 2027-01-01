import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  clearContingencyGraphSettings,
  computeContingencyGraph,
  exportContingencyGraph,
  getContingencyGraphSettings,
  saveContingencyGraphSettings,
  type ContingencyGraphOrientation,
  type ContingencyGraphParams,
  type ContingencyGraphType,
  type ContingencyPercentBase,
} from "../api/client";
import {
  DEFAULT_CONTINGENCY_STYLE,
  errorMessage,
  type GraphStyleDraft,
  isValidHexColor,
  parseGraphStyleDraft,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: ContingencyGraphParams = {
  graph_type: "grouped",
  orientation: "vertical",
  percent_base: "row",
  show_labels: true,
  show_expected_residuals: false,
  show_chi_square: false,
  chi_square_yates_correction: false,
  show_fisher_exact: false,
  style: DEFAULT_CONTINGENCY_STYLE,
};

const GRAPH_TYPES: { value: ContingencyGraphType; label: string }[] = [
  { value: "grouped", label: "Grouped bars" },
  { value: "stacked", label: "Stacked bars" },
  { value: "percent", label: "100% stacked bars" },
];

const PERCENT_BASES: { value: ContingencyPercentBase; label: string }[] = [
  { value: "row", label: "Row percentages" },
  { value: "column", label: "Column percentages" },
];

const ORIENTATIONS: { value: ContingencyGraphOrientation; label: string }[] = [
  { value: "vertical", label: "Vertical bars" },
  { value: "horizontal", label: "Horizontal bars" },
];

function graphTypeLabel(value: ContingencyGraphType): string {
  return GRAPH_TYPES.find((option) => option.value === value)?.label ?? value;
}

function percentAxisTitle(base: ContingencyPercentBase): string {
  return base === "column" ? "Percent of column" : "Percent of row";
}

const DEFAULT_AXIS_TITLES = ["Count", "Percent of row", "Percent of column"];

function syncAxisTitle(
  draft: GraphStyleDraft,
  graphType: ContingencyGraphType,
  percentBase: ContingencyPercentBase,
): GraphStyleDraft {
  const expected =
    graphType === "percent" ? percentAxisTitle(percentBase) : "Count";
  if (
    draft.y_axis_title === expected ||
    !DEFAULT_AXIS_TITLES.includes(draft.y_axis_title)
  ) {
    return draft;
  }
  return { ...draft, y_axis_title: expected };
}

const SETTINGS_FALLBACK =
  "Saved contingency graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK =
  "The contingency graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK =
  "The contingency graph settings could not be reset to defaults.";
const MAX_SERIES_COLORS = 50;

function reconcileSeriesColors(
  colors: string[],
  columnTitles: string[],
  fallbackColor: string,
): string[] {
  return columnTitles
    .slice(0, MAX_SERIES_COLORS)
    .map((_title, index) => colors[index] ?? fallbackColor);
}

function initialSeriesColors(
  style: ContingencyGraphParams["style"],
  columnTitles: string[],
): string[] {
  return reconcileSeriesColors(
    style.series_colors,
    columnTitles,
    style.color,
  );
}

export default function ContingencyGraphPanel({
  tableId,
  revision,
  readOnly,
  rowCount,
  columnTitles,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  rowCount: number;
  columnTitles: string[];
}) {
  const settingsQuery = useQuery({
    queryKey: ["contingency-graph-settings", tableId],
    queryFn: () => getContingencyGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Contingency count graph</h2>
        <p className="muted">Loading contingency graph settings…</p>
      </section>
    );
  }

  return (
    <ContingencyGraphPanelContent
      key={tableId}
      tableId={tableId}
      revision={revision}
      readOnly={readOnly}
      rowCount={rowCount}
      columnTitles={columnTitles}
      initialParams={settingsQuery.data?.params ?? DEFAULT_PARAMS}
      settingsLoadError={
        settingsQuery.isError
          ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK)
          : null
      }
    />
  );
}

function ContingencyGraphPanelContent({
  tableId,
  revision,
  readOnly,
  rowCount,
  columnTitles,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  rowCount: number;
  columnTitles: string[];
  initialParams: ContingencyGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [graphType, setGraphType] = useState(initialParams.graph_type);
  const [orientation, setOrientation] = useState(initialParams.orientation);
  const [percentBase, setPercentBase] = useState(initialParams.percent_base);
  const [showLabels, setShowLabels] = useState(initialParams.show_labels);
  const [showExpectedResiduals, setShowExpectedResiduals] = useState(
    initialParams.show_expected_residuals,
  );
  const [showChiSquare, setShowChiSquare] = useState(
    initialParams.show_chi_square,
  );
  const [chiSquareYates, setChiSquareYates] = useState(
    initialParams.chi_square_yates_correction,
  );
  const [showFisherExact, setShowFisherExact] = useState(
    initialParams.show_fisher_exact,
  );
  const [applied, setApplied] = useState<ContingencyGraphParams>(initialParams);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [seriesColors, setSeriesColors] = useState<string[]>(() =>
    initialSeriesColors(initialParams.style, columnTitles),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["contingency-graph", tableId, revision, applied],
    queryFn: () => computeContingencyGraph(tableId, applied),
  });
  const data = resultQuery.data;
  const fallbackColor = isValidHexColor(styleDraft.color)
    ? styleDraft.color
    : "#000000";
  const resolvedSeriesColors = reconcileSeriesColors(
    seriesColors,
    columnTitles,
    fallbackColor,
  );
  const seriesColorCount = Math.min(columnTitles.length, MAX_SERIES_COLORS);
  const isTwoByTwo = rowCount === 2 && columnTitles.length === 2;

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const invalidColorIndex = resolvedSeriesColors.findIndex(
      (color) => !isValidHexColor(color),
    );
    if (invalidColorIndex >= 0) {
      const title =
        columnTitles[invalidColorIndex] ?? `Column ${invalidColorIndex + 1}`;
      setFormError(
        `${title} color must be a six-digit hex color like #2f6f9f.`,
      );
      return;
    }
    const nextParams: ContingencyGraphParams = {
      graph_type: graphType,
      orientation,
      percent_base: percentBase,
      show_labels: showLabels,
      show_expected_residuals: showExpectedResiduals,
      show_chi_square: showChiSquare,
      chi_square_yates_correction: isTwoByTwo ? chiSquareYates : false,
      show_fisher_exact: isTwoByTwo ? showFisherExact : false,
      style: {
        ...parsedStyle.style,
        series_colors: resolvedSeriesColors,
      },
    };
    setSeriesColors(resolvedSeriesColors);
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveContingencyGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["contingency-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const changeGraphType = (next: ContingencyGraphType) => {
    setGraphType(next);
    setStyleDraft((draft) => syncAxisTitle(draft, next, percentBase));
  };

  const changeOrientation = (next: ContingencyGraphOrientation) => {
    setOrientation(next);
  };

  const changePercentBase = (next: ContingencyPercentBase) => {
    setPercentBase(next);
    setStyleDraft((draft) => syncAxisTitle(draft, "percent", next));
  };

  const resetToDefaults = () => {
    setFormError(null);
    setSettingsError(null);
    setResettingSettings(true);
    void clearContingencyGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        setGraphType(defaults.graph_type);
        setOrientation(defaults.orientation);
        setPercentBase(defaults.percent_base);
        setShowLabels(defaults.show_labels);
        setShowExpectedResiduals(defaults.show_expected_residuals);
        setShowChiSquare(defaults.show_chi_square);
        setChiSquareYates(defaults.chi_square_yates_correction);
        setShowFisherExact(defaults.show_fisher_exact);
        setStyleDraft(styleToDraft(defaults.style));
        setSeriesColors(initialSeriesColors(defaults.style, columnTitles));
        setApplied(defaults);
        queryClient.setQueryData(
          ["contingency-graph-settings", tableId],
          cleared,
        );
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(
      styleToDraft({
        ...DEFAULT_CONTINGENCY_STYLE,
        y_axis_title:
          graphType === "percent" ? percentAxisTitle(percentBase) : "Count",
      }),
    );
    setSeriesColors(initialSeriesColors(DEFAULT_CONTINGENCY_STYLE, columnTitles));
  };

  const updateSeriesColor = (index: number, color: string) => {
    setSeriesColors(
      resolvedSeriesColors.map((existing, position) =>
        position === index ? color : existing,
      ),
    );
  };

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Contingency count graph</h2>
          <p className="muted">
            Built on the server from the current table. Each row is a category on
            the x-axis (or y-axis for horizontal bars) and each count column is
            one bar series. Bars show raw counts, or row or column percentages
            for 100% stacked bars. The optional chi-square and Fisher exact test
            results come from the same Python analysis as the contingency
            analysis panel.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="contingency-graph-type">Graph type</label>
            <select
              id="contingency-graph-type"
              value={graphType}
              onChange={(event) =>
                changeGraphType(event.target.value as ContingencyGraphType)
              }
            >
              {GRAPH_TYPES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="contingency-graph-orientation">Orientation</label>
            <select
              id="contingency-graph-orientation"
              value={orientation}
              onChange={(event) =>
                changeOrientation(
                  event.target.value as ContingencyGraphOrientation,
                )
              }
            >
              {ORIENTATIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          {graphType === "percent" && (
            <div>
              <label htmlFor="contingency-graph-percent-base">Percent base</label>
              <select
                id="contingency-graph-percent-base"
                value={percentBase}
                onChange={(event) =>
                  changePercentBase(
                    event.target.value as ContingencyPercentBase,
                  )
                }
              >
                {PERCENT_BASES.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label htmlFor="contingency-graph-labels" className="inline-check">
              <input
                id="contingency-graph-labels"
                type="checkbox"
                checked={showLabels}
                onChange={(event) => setShowLabels(event.target.checked)}
              />{" "}
              {graphType === "percent"
                ? "Show percentage labels"
                : "Show count labels"}
            </label>
          </div>
          <div>
            <label
              htmlFor="contingency-graph-expected-residuals"
              className="inline-check"
            >
              <input
                id="contingency-graph-expected-residuals"
                type="checkbox"
                checked={showExpectedResiduals}
                onChange={(event) =>
                  setShowExpectedResiduals(event.target.checked)
                }
              />{" "}
              Show expected counts and residuals on hover
            </label>
          </div>
          <div>
            <label
              htmlFor="contingency-graph-chi-square"
              className="inline-check"
            >
              <input
                id="contingency-graph-chi-square"
                type="checkbox"
                checked={showChiSquare}
                onChange={(event) => setShowChiSquare(event.target.checked)}
              />{" "}
              Show chi-square test on graph
            </label>
          </div>
          {showChiSquare && isTwoByTwo && (
            <div>
              <label
                htmlFor="contingency-graph-chi-square-yates"
                className="inline-check"
              >
                <input
                  id="contingency-graph-chi-square-yates"
                  type="checkbox"
                  checked={chiSquareYates}
                  onChange={(event) =>
                    setChiSquareYates(event.target.checked)
                  }
                />{" "}
                Use Yates continuity correction (2 by 2 tables)
              </label>
            </div>
          )}
          {showChiSquare && !isTwoByTwo && (
            <p className="muted">
              Yates continuity correction is off because this table is not 2 by
              2.
            </p>
          )}
          {isTwoByTwo && (
            <div>
              <label
                htmlFor="contingency-graph-fisher-exact"
                className="inline-check"
              >
                <input
                  id="contingency-graph-fisher-exact"
                  type="checkbox"
                  checked={showFisherExact}
                  onChange={(event) => setShowFisherExact(event.target.checked)}
                />{" "}
                Show Fisher exact p-value on graph
              </label>
            </div>
          )}
          {!isTwoByTwo && (
            <p className="muted">
              Fisher exact test is available only for 2 by 2 tables.
            </p>
          )}
        </div>

        <GraphStyleControls
          idPrefix="contingency-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls={false}
          xTitleLabel="Category axis title"
          yTitleLabel="Value axis title"
        />

        <fieldset className="graph-style-controls">
          <legend>Series colors</legend>
          <div className="graph-style-grid">
            {columnTitles
              .slice(0, MAX_SERIES_COLORS)
              .map((title, index) => {
                const color = resolvedSeriesColors[index] ?? "";
                return (
                  <div className="graph-style-field" key={index}>
                    <label htmlFor={`contingency-series-color-${index}`}>
                      {title}
                    </label>
                    <div className="color-input-row">
                      <input
                        id={`contingency-series-color-${index}`}
                        type="color"
                        value={isValidHexColor(color) ? color : "#000000"}
                        onChange={(event) =>
                          updateSeriesColor(index, event.target.value)
                        }
                      />
                      <input
                        type="text"
                        aria-label={`${title} color hex value`}
                        value={color}
                        maxLength={7}
                        spellCheck={false}
                        onChange={(event) =>
                          updateSeriesColor(index, event.target.value)
                        }
                      />
                    </div>
                  </div>
                );
              })}
          </div>
        </fieldset>

        <div className="graph-form-actions graph-export-actions">
          <button
            type="submit"
            disabled={savingSettings || resettingSettings}
          >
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
      </form>)}

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating contingency graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: {graphTypeLabel(data.params.graph_type)},
            {" "}
            {data.params.orientation === "horizontal"
              ? "horizontal bars"
              : "vertical bars"}
            {data.params.graph_type === "percent"
              ? `, ${data.params.percent_base} percentages`
              : ""}
            ,{" "}
            {data.params.graph_type === "percent"
              ? "percentage labels"
              : "count labels"}{" "}
            {data.params.show_labels ? "on" : "off"}
            {data.params.show_expected_residuals
              ? ", expected counts and residuals on hover"
              : ""}
            {data.params.show_chi_square
              ? data.params.chi_square_yates_correction && isTwoByTwo
                ? ", chi-square test (Yates-corrected)"
                : ", chi-square test"
              : ""}
            {data.params.show_fisher_exact
              ? isTwoByTwo
                ? ", Fisher exact test"
                : ", Fisher exact test (not available)"
              : ""}
            ,{" "}
            {data.params.style.series_colors.length > 0 && seriesColorCount > 0
              ? `per-column colors (${seriesColorCount})`
              : `bar color ${data.params.style.color}`}
            .
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) =>
              exportContingencyGraph(tableId, data.params, params)
            }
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
