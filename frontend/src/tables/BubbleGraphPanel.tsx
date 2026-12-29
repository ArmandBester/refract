import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  clearBubbleGraphSettings,
  computeBubbleGraph,
  exportBubbleGraph,
  getBubbleGraphSettings,
  saveBubbleGraphSettings,
  type BubbleColorPalette,
  type BubbleColorRange,
  type BubbleGraphParams,
  type ColumnSpec,
} from "../api/client";
import {
  DEFAULT_BUBBLE_STYLE,
  errorMessage,
  parseGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: BubbleGraphParams = {
  x_column: 0,
  y_column: 1,
  size_column: null,
  color_column: null,
  show_size_legend: true,
  color_palette: "viridis",
  color_range: "auto",
  color_min: null,
  color_max: null,
  colorbar_title: "",
  style: DEFAULT_BUBBLE_STYLE,
};

const COLOR_PALETTES: { value: BubbleColorPalette; label: string }[] = [
  { value: "viridis", label: "Viridis" },
  { value: "plasma", label: "Plasma" },
  { value: "inferno", label: "Inferno" },
  { value: "magma", label: "Magma" },
  { value: "cividis", label: "Cividis" },
  { value: "blues", label: "Blues" },
];

const SETTINGS_FALLBACK = "Saved bubble plot settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The bubble plot settings could not be saved.";
const SETTINGS_RESET_FALLBACK = "The bubble plot settings could not be reset to defaults.";

function graphErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Bubble plot could not be computed.";
}

export default function BubbleGraphPanel({
  tableId,
  revision,
  columns,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
}) {
  const settingsQuery = useQuery({
    queryKey: ["bubble-graph-settings", tableId],
    queryFn: () => getBubbleGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Bubble plot</h2>
        <p className="muted">Loading bubble plot settings…</p>
      </section>
    );
  }

  const savedParams = settingsQuery.data?.saved ? settingsQuery.data.params : null;
  const initialParams = savedParams ?? (columns.length >= 2 ? DEFAULT_PARAMS : null);

  return (
    <BubbleGraphPanelContent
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

function BubbleGraphPanelContent({
  tableId,
  revision,
  columns,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
  initialParams: BubbleGraphParams | null;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [xColumn, setXColumn] = useState<string>(
    initialParams ? String(initialParams.x_column) : "0",
  );
  const [yColumn, setYColumn] = useState<string>(
    initialParams ? String(initialParams.y_column) : "1",
  );
  const [sizeColumn, setSizeColumn] = useState<string>(
    initialParams?.size_column === null || initialParams?.size_column === undefined
      ? ""
      : String(initialParams.size_column),
  );
  const [colorColumn, setColorColumn] = useState<string>(
    initialParams?.color_column === null || initialParams?.color_column === undefined
      ? ""
      : String(initialParams.color_column),
  );
  const [showSizeLegend, setShowSizeLegend] = useState<boolean>(
    initialParams?.show_size_legend ?? true,
  );
  const [colorPalette, setColorPalette] = useState<BubbleColorPalette>(
    initialParams?.color_palette ?? "viridis",
  );
  const [colorRange, setColorRange] = useState<BubbleColorRange>(
    initialParams?.color_range ?? "auto",
  );
  const [colorMin, setColorMin] = useState<string>(
    initialParams?.color_min === null || initialParams?.color_min === undefined
      ? ""
      : String(initialParams.color_min),
  );
  const [colorMax, setColorMax] = useState<string>(
    initialParams?.color_max === null || initialParams?.color_max === undefined
      ? ""
      : String(initialParams.color_max),
  );
  const [colorbarTitle, setColorbarTitle] = useState<string>(
    initialParams?.colorbar_title ?? "",
  );
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams?.style ?? DEFAULT_BUBBLE_STYLE),
  );
  const [applied, setApplied] = useState<BubbleGraphParams | null>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["bubble-graph", tableId, revision, applied],
    queryFn: () => computeBubbleGraph(tableId, applied!),
    enabled: applied !== null,
  });
  const data = resultQuery.data;

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const x = Number(xColumn);
    const y = Number(yColumn);
    if (!Number.isInteger(x) || x < 0 || x >= columns.length) {
      setFormError("Choose a valid X column.");
      return;
    }
    if (!Number.isInteger(y) || y < 0 || y >= columns.length) {
      setFormError("Choose a valid Y column.");
      return;
    }
    if (x === y) {
      setFormError("X and Y columns must be different.");
      return;
    }
    let size: number | null = null;
    if (sizeColumn !== "") {
      const parsed = Number(sizeColumn);
      if (!Number.isInteger(parsed) || parsed < 0 || parsed >= columns.length) {
        setFormError("Choose a valid size column.");
        return;
      }
      if (parsed === x || parsed === y) {
        setFormError("Size column must differ from X and Y.");
        return;
      }
      size = parsed;
    }
    let color: number | null = null;
    if (colorColumn !== "") {
      const parsed = Number(colorColumn);
      if (!Number.isInteger(parsed) || parsed < 0 || parsed >= columns.length) {
        setFormError("Choose a valid color column.");
        return;
      }
      if (parsed === x || parsed === y || parsed === size) {
        setFormError("Color column must differ from the other columns.");
        return;
      }
      color = parsed;
    }
    let min: number | null = null;
    let max: number | null = null;
    if (colorRange === "fixed") {
      const parsedMin = Number(colorMin);
      const parsedMax = Number(colorMax);
      if (colorMin.trim() === "" || !Number.isFinite(parsedMin)) {
        setFormError("Enter a finite minimum color value.");
        return;
      }
      if (colorMax.trim() === "" || !Number.isFinite(parsedMax)) {
        setFormError("Enter a finite maximum color value.");
        return;
      }
      if (parsedMin >= parsedMax) {
        setFormError("Minimum color value must be less than maximum.");
        return;
      }
      min = parsedMin;
      max = parsedMax;
    }
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: BubbleGraphParams = {
      x_column: x,
      y_column: y,
      size_column: size,
      color_column: color,
      show_size_legend: showSizeLegend,
      color_palette: colorPalette,
      color_range: colorRange,
      color_min: min,
      color_max: max,
      colorbar_title: colorbarTitle,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveBubbleGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["bubble-graph-settings", tableId], saved);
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
    void clearBubbleGraphSettings(tableId)
      .then((cleared) => {
        const defaults = columns.length >= 2 ? cleared.params : null;
        if (defaults) {
          setXColumn(String(defaults.x_column));
          setYColumn(String(defaults.y_column));
          setSizeColumn(
            defaults.size_column === null || defaults.size_column === undefined
              ? ""
              : String(defaults.size_column),
          );
          setColorColumn(
            defaults.color_column === null || defaults.color_column === undefined
              ? ""
              : String(defaults.color_column),
          );
          setShowSizeLegend(defaults.show_size_legend);
          setColorPalette(defaults.color_palette);
          setColorRange(defaults.color_range);
          setColorMin(
            defaults.color_min === null ? "" : String(defaults.color_min),
          );
          setColorMax(
            defaults.color_max === null ? "" : String(defaults.color_max),
          );
          setColorbarTitle(defaults.colorbar_title);
          setStyleDraft(styleToDraft(defaults.style));
        }
        setApplied(defaults);
        queryClient.setQueryData(["bubble-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const columnOption = (index: number) => (
    <option key={index} value={String(index)}>
      {columns[index]?.title?.trim() || `Column ${index + 1}`}
    </option>
  );

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Bubble plot</h2>
          <p className="muted">
            Built on the server from selected table columns. X and Y set position,
            an optional column sets bubble size, and an optional column sets color.
            Hover shows X, Y, and any selected size and color values. When a size
            column is selected, a size legend shows reference bubble values.
            Rows with missing or non-numeric X or Y are skipped.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-x-column">X column</label>
            <select
              id="bubble-x-column"
              value={xColumn}
              onChange={(event) => setXColumn(event.target.value)}
            >
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-y-column">Y column</label>
            <select
              id="bubble-y-column"
              value={yColumn}
              onChange={(event) => setYColumn(event.target.value)}
            >
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-size-column">Size column (optional)</label>
            <select
              id="bubble-size-column"
              value={sizeColumn}
              onChange={(event) => setSizeColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-color-column">Color column (optional)</label>
            <select
              id="bubble-color-column"
              value={colorColumn}
              onChange={(event) => setColorColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-size-legend" className="inline-check">
              <input
                id="bubble-size-legend"
                type="checkbox"
                checked={showSizeLegend}
                onChange={(event) => setShowSizeLegend(event.target.checked)}
              />{" "}
              Show size legend
            </label>
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-color-palette">Color palette</label>
            <select
              id="bubble-color-palette"
              value={colorPalette}
              onChange={(event) =>
                setColorPalette(event.target.value as BubbleColorPalette)
              }
            >
              {COLOR_PALETTES.map((palette) => (
                <option key={palette.value} value={palette.value}>
                  {palette.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-color-range">Color range</label>
            <select
              id="bubble-color-range"
              value={colorRange}
              onChange={(event) =>
                setColorRange(event.target.value as BubbleColorRange)
              }
            >
              <option value="auto">Automatic</option>
              <option value="fixed">Fixed</option>
            </select>
          </div>
          {colorRange === "fixed" && (
            <>
              <div>
                <label htmlFor="bubble-color-min">Color minimum</label>
                <input
                  id="bubble-color-min"
                  type="number"
                  step="any"
                  value={colorMin}
                  onChange={(event) => setColorMin(event.target.value)}
                />
              </div>
              <div>
                <label htmlFor="bubble-color-max">Color maximum</label>
                <input
                  id="bubble-color-max"
                  type="number"
                  step="any"
                  value={colorMax}
                  onChange={(event) => setColorMax(event.target.value)}
                />
              </div>
            </>
          )}
          <div>
            <label htmlFor="bubble-colorbar-title">Colorbar title</label>
            <input
              id="bubble-colorbar-title"
              type="text"
              value={colorbarTitle}
              maxLength={200}
              placeholder="Use column name"
              onChange={(event) => setColorbarTitle(event.target.value)}
            />
          </div>
        </div>

        <GraphStyleControls
          idPrefix="bubble-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => setStyleDraft(styleToDraft(DEFAULT_BUBBLE_STYLE))}
          showPointControls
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
      {applied !== null && resultQuery.isLoading && <p>Generating bubble plot…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: X {data.x_column_title}; Y {data.y_column_title}
            {data.params.size_column !== null && data.params.show_size_legend
              ? "; size legend on"
              : ""}
            .
          </p>
          {data.figure.data.length > 0 && (
            <>
              <PlotlyChart figure={data.figure} />
              <GraphExportControls
                tableId={tableId}
                onExport={(params) => exportBubbleGraph(tableId, data.params, params)}
              />
            </>
          )}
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
