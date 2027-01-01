import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  clearBubbleGraphSettings,
  computeBubbleGraph,
  exportBubbleGraph,
  exportBubbleInfluenceGraph,
  getBubbleGraphSettings,
  saveBubbleGraphSettings,
  type BubbleAxisScale,
  type BubbleColorColumnType,
  type BubbleColorPalette,
  type BubbleGraphParams,
  type BubbleLabelOverlapMode,
  type BubbleLabelPosition,
  type BubbleLabelSource,
  type BubbleSizeLegendPosition,
  type ColumnSpec,
} from "../api/client";
import {
  DEFAULT_BUBBLE_STYLE,
  errorMessage,
  isValidHexColor,
  parseGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import AnalysisTableExportButton from "./AnalysisTableExportButton";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: BubbleGraphParams = {
  x_column: 0,
  y_column: 1,
  size_column: null,
  color_column: null,
  x_error_column: null,
  x_error_lower_column: null,
  x_error_upper_column: null,
  y_error_column: null,
  y_error_lower_column: null,
  y_error_upper_column: null,
  color_column_type: "auto",
  show_size_legend: true,
  size_legend_position: "auto",
  x_axis_scale: "linear",
  y_axis_scale: "linear",
  x_reference_lines: [],
  y_reference_lines: [],
  x_axis_min: null,
  x_axis_max: null,
  y_axis_min: null,
  y_axis_max: null,
  bubble_min_size: 4,
  bubble_max_size: 50,
  bubble_opacity: 0.7,
  bubble_outline_color: "#ffffff",
  bubble_outline_width: 0.5,
  size_range_min: null,
  size_range_max: null,
  color_palette: "viridis",
  category_order: [],
  category_colors: {},
  color_min: null,
  color_max: null,
  color_midpoint: null,
  colorbar_title: "",
  label_source: "none",
  label_column: null,
  label_position: "above",
  label_overlap_mode: "show",
  trend_line: "none",
  trend_line_confidence_level: 0.95,
  trend_line_standardized_residual_threshold: 2.0,
  trend_line_weighted_by_size: false,
  trend_line_refit_omitting_flagged: false,
  trend_line_refit_max_rounds: 5,
  style: DEFAULT_BUBBLE_STYLE,
};

const COLOR_PALETTES: { value: BubbleColorPalette; label: string }[] = [
  { value: "viridis", label: "Viridis" },
  { value: "plasma", label: "Plasma" },
  { value: "inferno", label: "Inferno" },
  { value: "magma", label: "Magma" },
  { value: "cividis", label: "Cividis" },
  { value: "blues", label: "Blues" },
  { value: "rdbu", label: "Red-blue" },
  { value: "rdylgn", label: "Red-yellow-green" },
  { value: "spectral", label: "Spectral" },
  { value: "bluered", label: "Blue-red" },
];

const SETTINGS_FALLBACK = "Saved bubble plot settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The bubble plot settings could not be saved.";
const SETTINGS_RESET_FALLBACK = "The bubble plot settings could not be reset to defaults.";

function graphErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Bubble plot could not be computed.";
}

function parseCategoryOrder(raw: string): { values: string[]; error: string | null } {
  if (raw.trim() === "") return { values: [], error: null };
  const values: string[] = [];
  for (const part of raw.split(",")) {
    const value = part.trim();
    if (value === "") {
      return {
        values: [],
        error: "Enter category order as comma-separated names.",
      };
    }
    values.push(value);
  }
  if (new Set(values).size !== values.length) {
    return { values: [], error: "Category order names must be unique." };
  }
  return { values, error: null };
}

function parseCategoryColors(raw: string): {
  values: Record<string, string>;
  error: string | null;
} {
  if (raw.trim() === "") return { values: {}, error: null };
  const values: Record<string, string> = {};
  for (const part of raw.split(",")) {
    const entry = part.trim();
    const separator = entry.indexOf("=");
    if (separator <= 0) {
      return {
        values: {},
        error: "Enter category colors as name=#rrggbb pairs separated by commas.",
      };
    }
    const name = entry.slice(0, separator).trim();
    const color = entry.slice(separator + 1).trim();
    if (name === "" || !isValidHexColor(color)) {
      return {
        values: {},
        error: "Enter category colors as name=#rrggbb pairs separated by commas.",
      };
    }
    if (name in values) {
      return { values: {}, error: "Category color names must be unique." };
    }
    values[name] = color;
  }
  return { values, error: null };
}

function parseReferenceLines(
  raw: string,
  axis: string,
  logScale: boolean,
): { values: number[]; error: string | null } {
  if (raw.trim() === "") return { values: [], error: null };
  const values: number[] = [];
  for (const part of raw.split(",")) {
    const text = part.trim();
    const value = Number(text);
    if (text === "" || !Number.isFinite(value)) {
      return {
        values: [],
        error: `Enter ${axis} reference lines as comma-separated numbers.`,
      };
    }
    if (logScale && value <= 0) {
      return {
        values: [],
        error: `${axis} reference lines must be positive on a log scale.`,
      };
    }
    values.push(value);
  }
  if (new Set(values).size !== values.length) {
    return { values: [], error: `${axis} reference lines must be unique.` };
  }
  return { values, error: null };
}

function optionalNumberText(value: number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function parseAxisRange(
  rawMin: string,
  rawMax: string,
  axis: string,
  logScale: boolean,
): { min: number | null; max: number | null; error: string | null } {
  const emptyMin = rawMin.trim() === "";
  const emptyMax = rawMax.trim() === "";
  if (emptyMin && emptyMax) return { min: null, max: null, error: null };
  const fail = (error: string) => ({ min: null, max: null, error });
  if (emptyMin || emptyMax) {
    return fail(`Enter both ${axis} axis range values, or leave both blank.`);
  }
  const min = Number(rawMin);
  const max = Number(rawMax);
  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return fail(`Enter finite ${axis} axis range values.`);
  }
  if (min >= max) {
    return fail(`${axis} axis minimum must be less than maximum.`);
  }
  if (logScale && min <= 0) {
    return fail(`${axis} axis range values must be positive on a log scale.`);
  }
  return { min, max, error: null };
}

export default function BubbleGraphPanel({
  tableId,
  revision,
  readOnly,
  columns,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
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
      readOnly={readOnly}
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
  readOnly,
  columns,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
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
  const [xErrorColumn, setXErrorColumn] = useState<string>(
    initialParams?.x_error_column === null || initialParams?.x_error_column === undefined
      ? ""
      : String(initialParams.x_error_column),
  );
  const [yErrorColumn, setYErrorColumn] = useState<string>(
    initialParams?.y_error_column === null || initialParams?.y_error_column === undefined
      ? ""
      : String(initialParams.y_error_column),
  );
  const [xErrorLowerColumn, setXErrorLowerColumn] = useState<string>(
    initialParams?.x_error_lower_column === null ||
    initialParams?.x_error_lower_column === undefined
      ? ""
      : String(initialParams.x_error_lower_column),
  );
  const [xErrorUpperColumn, setXErrorUpperColumn] = useState<string>(
    initialParams?.x_error_upper_column === null ||
    initialParams?.x_error_upper_column === undefined
      ? ""
      : String(initialParams.x_error_upper_column),
  );
  const [yErrorLowerColumn, setYErrorLowerColumn] = useState<string>(
    initialParams?.y_error_lower_column === null ||
    initialParams?.y_error_lower_column === undefined
      ? ""
      : String(initialParams.y_error_lower_column),
  );
  const [yErrorUpperColumn, setYErrorUpperColumn] = useState<string>(
    initialParams?.y_error_upper_column === null ||
    initialParams?.y_error_upper_column === undefined
      ? ""
      : String(initialParams.y_error_upper_column),
  );
  const [colorColumnType, setColorColumnType] = useState<BubbleColorColumnType>(
    initialParams?.color_column_type ?? "auto",
  );
  const [showSizeLegend, setShowSizeLegend] = useState<boolean>(
    initialParams?.show_size_legend ?? true,
  );
  const [sizeLegendPosition, setSizeLegendPosition] =
    useState<BubbleSizeLegendPosition>(
      initialParams?.size_legend_position ?? "auto",
    );
  const [xAxisScale, setXAxisScale] = useState<BubbleAxisScale>(
    initialParams?.x_axis_scale ?? "linear",
  );
  const [yAxisScale, setYAxisScale] = useState<BubbleAxisScale>(
    initialParams?.y_axis_scale ?? "linear",
  );
  const [xReferenceLines, setXReferenceLines] = useState<string>(
    (initialParams?.x_reference_lines ?? []).join(", "),
  );
  const [yReferenceLines, setYReferenceLines] = useState<string>(
    (initialParams?.y_reference_lines ?? []).join(", "),
  );
  const [xAxisMin, setXAxisMin] = useState<string>(
    optionalNumberText(initialParams?.x_axis_min),
  );
  const [xAxisMax, setXAxisMax] = useState<string>(
    optionalNumberText(initialParams?.x_axis_max),
  );
  const [yAxisMin, setYAxisMin] = useState<string>(
    optionalNumberText(initialParams?.y_axis_min),
  );
  const [yAxisMax, setYAxisMax] = useState<string>(
    optionalNumberText(initialParams?.y_axis_max),
  );
  const [bubbleMinSize, setBubbleMinSize] = useState<string>(
    String(initialParams?.bubble_min_size ?? 4),
  );
  const [bubbleMaxSize, setBubbleMaxSize] = useState<string>(
    String(initialParams?.bubble_max_size ?? 50),
  );
  const [bubbleOpacity, setBubbleOpacity] = useState<string>(
    String(initialParams?.bubble_opacity ?? 0.7),
  );
  const [bubbleOutlineColor, setBubbleOutlineColor] = useState<string>(
    initialParams?.bubble_outline_color ?? "#ffffff",
  );
  const [bubbleOutlineWidth, setBubbleOutlineWidth] = useState<string>(
    String(initialParams?.bubble_outline_width ?? 0.5),
  );
  const [sizeRangeMin, setSizeRangeMin] = useState<string>(
    initialParams?.size_range_min === null || initialParams?.size_range_min === undefined
      ? ""
      : String(initialParams.size_range_min),
  );
  const [sizeRangeMax, setSizeRangeMax] = useState<string>(
    initialParams?.size_range_max === null || initialParams?.size_range_max === undefined
      ? ""
      : String(initialParams.size_range_max),
  );
  const [colorPalette, setColorPalette] = useState<BubbleColorPalette>(
    initialParams?.color_palette ?? "viridis",
  );
  const [categoryOrder, setCategoryOrder] = useState<string>(
    (initialParams?.category_order ?? []).join(", "),
  );
  const [categoryColors, setCategoryColors] = useState<string>(
    Object.entries(initialParams?.category_colors ?? {})
      .map(([name, color]) => `${name}=${color}`)
      .join(", "),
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
  const [colorMidpoint, setColorMidpoint] = useState<string>(
    initialParams?.color_midpoint === null || initialParams?.color_midpoint === undefined
      ? ""
      : String(initialParams.color_midpoint),
  );
  const [colorbarTitle, setColorbarTitle] = useState<string>(
    initialParams?.colorbar_title ?? "",
  );
  const [labelSource, setLabelSource] = useState<BubbleLabelSource>(
    initialParams?.label_source ?? "none",
  );
  const [labelColumn, setLabelColumn] = useState<string>(
    initialParams?.label_column === null || initialParams?.label_column === undefined
      ? ""
      : String(initialParams.label_column),
  );
  const [labelPosition, setLabelPosition] = useState<BubbleLabelPosition>(
    initialParams?.label_position ?? "above",
  );
  const [labelOverlapMode, setLabelOverlapMode] = useState<BubbleLabelOverlapMode>(
    initialParams?.label_overlap_mode ?? "show",
  );
  const [trendLine, setTrendLine] = useState<
    "none" | "linear" | "linear_by_category"
  >(initialParams?.trend_line ?? "none");
  const [trendLineWeightedBySize, setTrendLineWeightedBySize] = useState<boolean>(
    initialParams?.trend_line_weighted_by_size ?? false,
  );
  const [trendLineRefitOmittingFlagged, setTrendLineRefitOmittingFlagged] =
    useState<boolean>(initialParams?.trend_line_refit_omitting_flagged ?? false);
  const [trendLineRefitMaxRounds, setTrendLineRefitMaxRounds] = useState<string>(
    String(initialParams?.trend_line_refit_max_rounds ?? 5),
  );
  const [trendLineConfidenceLevel, setTrendLineConfidenceLevel] = useState<string>(
    initialParams?.trend_line_confidence_level === null ||
    initialParams?.trend_line_confidence_level === undefined
      ? "0.95"
      : String(initialParams.trend_line_confidence_level),
  );
  const [trendLineStandardizedResidualThreshold, setTrendLineStandardizedResidualThreshold] =
    useState<string>(
      String(initialParams?.trend_line_standardized_residual_threshold ?? 2.0),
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
    const parsedBubbleMin = Number(bubbleMinSize);
    const parsedBubbleMax = Number(bubbleMaxSize);
    if (
      bubbleMinSize.trim() === "" ||
      !Number.isFinite(parsedBubbleMin) ||
      parsedBubbleMin < 0 ||
      parsedBubbleMin > 200
    ) {
      setFormError("Enter a bubble minimum size from 0 to 200.");
      return;
    }
    if (
      bubbleMaxSize.trim() === "" ||
      !Number.isFinite(parsedBubbleMax) ||
      parsedBubbleMax < 0 ||
      parsedBubbleMax > 200
    ) {
      setFormError("Enter a bubble maximum size from 0 to 200.");
      return;
    }
    if (parsedBubbleMin >= parsedBubbleMax) {
      setFormError("Minimum bubble size must be less than maximum.");
      return;
    }
    const parsedOpacity = Number(bubbleOpacity);
    if (
      bubbleOpacity.trim() === "" ||
      !Number.isFinite(parsedOpacity) ||
      parsedOpacity < 0 ||
      parsedOpacity > 1
    ) {
      setFormError("Enter a bubble opacity from 0 to 1.");
      return;
    }
    if (!isValidHexColor(bubbleOutlineColor)) {
      setFormError("Enter a six-digit hex outline color.");
      return;
    }
    const parsedOutlineWidth = Number(bubbleOutlineWidth);
    if (
      bubbleOutlineWidth.trim() === "" ||
      !Number.isFinite(parsedOutlineWidth) ||
      parsedOutlineWidth < 0 ||
      parsedOutlineWidth > 10
    ) {
      setFormError("Enter an outline width from 0 to 10.");
      return;
    }
    let sizeMin: number | null = null;
    let sizeMax: number | null = null;
    const hasSizeMin = sizeRangeMin.trim() !== "";
    const hasSizeMax = sizeRangeMax.trim() !== "";
    if (hasSizeMin || hasSizeMax) {
      const parsedSizeMin = Number(sizeRangeMin);
      const parsedSizeMax = Number(sizeRangeMax);
      if (!hasSizeMin || !hasSizeMax) {
        setFormError("Enter both size range values, or leave both blank.");
        return;
      }
      if (!Number.isFinite(parsedSizeMin) || !Number.isFinite(parsedSizeMax)) {
        setFormError("Enter finite size range values.");
        return;
      }
      if (parsedSizeMin < 0) {
        setFormError("Size range values must be zero or greater.");
        return;
      }
      if (parsedSizeMin >= parsedSizeMax) {
        setFormError("Minimum size range value must be less than maximum.");
        return;
      }
      sizeMin = parsedSizeMin;
      sizeMax = parsedSizeMax;
    }
    let labelColumnIndex: number | null = null;
    if (labelSource === "column") {
      if (labelColumn === "") {
        setFormError("Choose a label column.");
        return;
      }
      const parsedLabel = Number(labelColumn);
      if (!Number.isInteger(parsedLabel) || parsedLabel < 0 || parsedLabel >= columns.length) {
        setFormError("Choose a valid label column.");
        return;
      }
      if (
        parsedLabel === x ||
        parsedLabel === y ||
        parsedLabel === size ||
        parsedLabel === color
      ) {
        setFormError("Label column must differ from the other columns.");
        return;
      }
      labelColumnIndex = parsedLabel;
    }
    let xError: number | null = null;
    if (xErrorColumn !== "") {
      const parsedXError = Number(xErrorColumn);
      if (
        !Number.isInteger(parsedXError) ||
        parsedXError < 0 ||
        parsedXError >= columns.length
      ) {
        setFormError("Choose a valid X error column.");
        return;
      }
      xError = parsedXError;
    }
    let yError: number | null = null;
    if (yErrorColumn !== "") {
      const parsedYError = Number(yErrorColumn);
      if (
        !Number.isInteger(parsedYError) ||
        parsedYError < 0 ||
        parsedYError >= columns.length
      ) {
        setFormError("Choose a valid Y error column.");
        return;
      }
      yError = parsedYError;
    }
    const parseOptionalErrorColumn = (
      value: string,
      label: string,
    ): number | null => {
      if (value === "") {
        return null;
      }
      const parsed = Number(value);
      if (
        !Number.isInteger(parsed) ||
        parsed < 0 ||
        parsed >= columns.length
      ) {
        setFormError(`Choose a valid ${label}.`);
        return null;
      }
      return parsed;
    };
    const xErrorLower = parseOptionalErrorColumn(
      xErrorLowerColumn,
      "X error lower column",
    );
    if (xErrorColumn !== "" && xErrorLowerColumn !== "") {
      setFormError("Choose either symmetric or asymmetric X error columns, not both.");
      return;
    }
    if (xErrorLowerColumn !== "" && xErrorUpperColumn === "") {
      setFormError("Set both X error lower and upper columns.");
      return;
    }
    if (xErrorUpperColumn !== "" && xErrorLowerColumn === "") {
      setFormError("Set both X error lower and upper columns.");
      return;
    }
    const xErrorUpper = parseOptionalErrorColumn(
      xErrorUpperColumn,
      "X error upper column",
    );
    const yErrorLower = parseOptionalErrorColumn(
      yErrorLowerColumn,
      "Y error lower column",
    );
    if (yErrorColumn !== "" && yErrorLowerColumn !== "") {
      setFormError("Choose either symmetric or asymmetric Y error columns, not both.");
      return;
    }
    if (yErrorLowerColumn !== "" && yErrorUpperColumn === "") {
      setFormError("Set both Y error lower and upper columns.");
      return;
    }
    if (yErrorUpperColumn !== "" && yErrorLowerColumn === "") {
      setFormError("Set both Y error lower and upper columns.");
      return;
    }
    const yErrorUpper = parseOptionalErrorColumn(
      yErrorUpperColumn,
      "Y error upper column",
    );
    if (xErrorLowerColumn !== "" && xErrorLower === null) return;
    if (xErrorUpperColumn !== "" && xErrorUpper === null) return;
    if (yErrorLowerColumn !== "" && yErrorLower === null) return;
    if (yErrorUpperColumn !== "" && yErrorUpper === null) return;
    const selectedColumns = [
      x,
      y,
      size,
      color,
      labelColumnIndex,
      xError,
      xErrorLower,
      xErrorUpper,
      yError,
      yErrorLower,
      yErrorUpper,
    ].filter((value): value is number => value !== null);
    if (new Set(selectedColumns).size !== selectedColumns.length) {
      setFormError("Bubble plot columns must be distinct.");
      return;
    }
    let min: number | null = null;
    let max: number | null = null;
    const hasMin = colorMin.trim() !== "";
    const hasMax = colorMax.trim() !== "";
    if (hasMin || hasMax) {
      const parsedMin = Number(colorMin);
      const parsedMax = Number(colorMax);
      if (!hasMin || !hasMax) {
        setFormError("Enter both color range values, or leave both blank.");
        return;
      }
      if (!Number.isFinite(parsedMin) || !Number.isFinite(parsedMax)) {
        setFormError("Enter finite color range values.");
        return;
      }
      if (parsedMin >= parsedMax) {
        setFormError("Minimum color value must be less than maximum.");
        return;
      }
      min = parsedMin;
      max = parsedMax;
    }
    let midpoint: number | null = null;
    const hasMidpoint = colorMidpoint.trim() !== "";
    if (hasMidpoint) {
      const parsedMidpoint = Number(colorMidpoint);
      if (!Number.isFinite(parsedMidpoint)) {
        setFormError("Enter a finite color midpoint.");
        return;
      }
      if (min !== null && max !== null && !(min < parsedMidpoint && parsedMidpoint < max)) {
        setFormError("Color midpoint must be between the color range values.");
        return;
      }
      midpoint = parsedMidpoint;
    }
    const parsedXReference = parseReferenceLines(
      xReferenceLines,
      "X",
      xAxisScale === "log",
    );
    if (parsedXReference.error !== null) {
      setFormError(parsedXReference.error);
      return;
    }
    const parsedYReference = parseReferenceLines(
      yReferenceLines,
      "Y",
      yAxisScale === "log",
    );
    if (parsedYReference.error !== null) {
      setFormError(parsedYReference.error);
      return;
    }
    const parsedXAxisRange = parseAxisRange(
      xAxisMin,
      xAxisMax,
      "X",
      xAxisScale === "log",
    );
    if (parsedXAxisRange.error !== null) {
      setFormError(parsedXAxisRange.error);
      return;
    }
    const parsedYAxisRange = parseAxisRange(
      yAxisMin,
      yAxisMax,
      "Y",
      yAxisScale === "log",
    );
    if (parsedYAxisRange.error !== null) {
      setFormError(parsedYAxisRange.error);
      return;
    }
    const parsedCategoryOrder = parseCategoryOrder(categoryOrder);
    if (parsedCategoryOrder.error !== null) {
      setFormError(parsedCategoryOrder.error);
      return;
    }
    const parsedCategoryColors = parseCategoryColors(categoryColors);
    if (parsedCategoryColors.error !== null) {
      setFormError(parsedCategoryColors.error);
      return;
    }
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const parsedTrendConfidence = Number(trendLineConfidenceLevel);
    if (
      trendLineConfidenceLevel.trim() === "" ||
      !Number.isFinite(parsedTrendConfidence) ||
      parsedTrendConfidence <= 0 ||
      parsedTrendConfidence >= 1
    ) {
      setFormError("Enter a trend line confidence level between 0 and 1.");
      return;
    }
    const parsedTrendStandardizedResidualThreshold = Number(
      trendLineStandardizedResidualThreshold,
    );
    if (
      trendLineStandardizedResidualThreshold.trim() === "" ||
      !Number.isFinite(parsedTrendStandardizedResidualThreshold) ||
      parsedTrendStandardizedResidualThreshold <= 0
    ) {
      setFormError(
        "Enter a trend line standardized residual threshold greater than 0.",
      );
      return;
    }
    const nextParams: BubbleGraphParams = {
      x_column: x,
      y_column: y,
      size_column: size,
      color_column: color,
      x_error_column: xError,
      x_error_lower_column: xErrorLower,
      x_error_upper_column: xErrorUpper,
      y_error_column: yError,
      y_error_lower_column: yErrorLower,
      y_error_upper_column: yErrorUpper,
      color_column_type: colorColumnType,
      show_size_legend: showSizeLegend,
      size_legend_position: sizeLegendPosition,
      x_axis_scale: xAxisScale,
      y_axis_scale: yAxisScale,
      x_reference_lines: parsedXReference.values,
      y_reference_lines: parsedYReference.values,
      x_axis_min: parsedXAxisRange.min,
      x_axis_max: parsedXAxisRange.max,
      y_axis_min: parsedYAxisRange.min,
      y_axis_max: parsedYAxisRange.max,
      bubble_min_size: parsedBubbleMin,
      bubble_max_size: parsedBubbleMax,
      bubble_opacity: parsedOpacity,
      bubble_outline_color: bubbleOutlineColor,
      bubble_outline_width: parsedOutlineWidth,
      size_range_min: sizeMin,
      size_range_max: sizeMax,
      color_palette: colorPalette,
      category_order: parsedCategoryOrder.values,
      category_colors: parsedCategoryColors.values,
      color_min: min,
      color_max: max,
      color_midpoint: midpoint,
      colorbar_title: colorbarTitle,
      label_source: labelSource,
      label_column: labelColumnIndex,
      label_position: labelPosition,
      label_overlap_mode: labelOverlapMode,
      trend_line: trendLine,
      trend_line_confidence_level: parsedTrendConfidence,
      trend_line_standardized_residual_threshold:
        parsedTrendStandardizedResidualThreshold,
      trend_line_weighted_by_size: trendLineWeightedBySize,
      trend_line_refit_omitting_flagged: trendLineRefitOmittingFlagged,
      trend_line_refit_max_rounds: Number(trendLineRefitMaxRounds) || 5,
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
          setXErrorColumn(
            defaults.x_error_column === null || defaults.x_error_column === undefined
              ? ""
              : String(defaults.x_error_column),
          );
          setXErrorLowerColumn(
            defaults.x_error_lower_column === null ||
            defaults.x_error_lower_column === undefined
              ? ""
              : String(defaults.x_error_lower_column),
          );
          setXErrorUpperColumn(
            defaults.x_error_upper_column === null ||
            defaults.x_error_upper_column === undefined
              ? ""
              : String(defaults.x_error_upper_column),
          );
          setYErrorColumn(
            defaults.y_error_column === null || defaults.y_error_column === undefined
              ? ""
              : String(defaults.y_error_column),
          );
          setYErrorLowerColumn(
            defaults.y_error_lower_column === null ||
            defaults.y_error_lower_column === undefined
              ? ""
              : String(defaults.y_error_lower_column),
          );
          setYErrorUpperColumn(
            defaults.y_error_upper_column === null ||
            defaults.y_error_upper_column === undefined
              ? ""
              : String(defaults.y_error_upper_column),
          );
          setColorColumnType(defaults.color_column_type);
          setShowSizeLegend(defaults.show_size_legend);
          setSizeLegendPosition(defaults.size_legend_position);
          setXAxisScale(defaults.x_axis_scale);
          setYAxisScale(defaults.y_axis_scale);
          setXReferenceLines(defaults.x_reference_lines.join(", "));
          setYReferenceLines(defaults.y_reference_lines.join(", "));
          setXAxisMin(optionalNumberText(defaults.x_axis_min));
          setXAxisMax(optionalNumberText(defaults.x_axis_max));
          setYAxisMin(optionalNumberText(defaults.y_axis_min));
          setYAxisMax(optionalNumberText(defaults.y_axis_max));
          setBubbleMinSize(String(defaults.bubble_min_size));
          setBubbleMaxSize(String(defaults.bubble_max_size));
          setBubbleOpacity(String(defaults.bubble_opacity));
          setBubbleOutlineColor(defaults.bubble_outline_color);
          setBubbleOutlineWidth(String(defaults.bubble_outline_width));
          setSizeRangeMin(
            defaults.size_range_min === null ? "" : String(defaults.size_range_min),
          );
          setSizeRangeMax(
            defaults.size_range_max === null ? "" : String(defaults.size_range_max),
          );
          setColorPalette(defaults.color_palette);
          setCategoryOrder(defaults.category_order.join(", "));
          setCategoryColors(
            Object.entries(defaults.category_colors)
              .map(([name, color]) => `${name}=${color}`)
              .join(", "),
          );
          setColorMin(
            defaults.color_min === null ? "" : String(defaults.color_min),
          );
          setColorMax(
            defaults.color_max === null ? "" : String(defaults.color_max),
          );
          setColorMidpoint(
            defaults.color_midpoint === null ? "" : String(defaults.color_midpoint),
          );
          setColorbarTitle(defaults.colorbar_title);
          setLabelSource(defaults.label_source);
          setLabelColumn(
            defaults.label_column === null
              ? ""
              : String(defaults.label_column),
          );
          setLabelPosition(defaults.label_position);
          setLabelOverlapMode(defaults.label_overlap_mode);
          setTrendLine(defaults.trend_line ?? "none");
          setTrendLineWeightedBySize(defaults.trend_line_weighted_by_size ?? false);
          setTrendLineRefitOmittingFlagged(
            defaults.trend_line_refit_omitting_flagged ?? false,
          );
          setTrendLineRefitMaxRounds(
            String(defaults.trend_line_refit_max_rounds ?? 5),
          );
          setTrendLineConfidenceLevel(
            defaults.trend_line_confidence_level === null ||
            defaults.trend_line_confidence_level === undefined
              ? "0.95"
              : String(defaults.trend_line_confidence_level),
          );
          setTrendLineStandardizedResidualThreshold(
            String(defaults.trend_line_standardized_residual_threshold ?? 2.0),
          );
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
            A color column can be read as text categories, numeric values, or detected
            from the data. Hover shows X, Y, and any selected size and color values. When a size
            column is selected, a size legend shows reference bubble values. Size
            controls set the bubble diameter range and the data range used to scale
            it. Opacity and outline controls help separate overlapping bubbles. X and
            Y axes can use linear or log scales, fixed ranges, and optional reference lines. Text
            color columns can use custom category order and colors. Rows with zero
            size are skipped. Point labels can come from a text
            column, the row number, or a case label.             An optional linear trend line
            shows the fit equation and R². Optional columns can set
            symmetric error bars for X and Y. Rows with missing or
            non-numeric X or Y are skipped.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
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
          <div>
            <label htmlFor="bubble-size-legend-position">
              Size legend position
            </label>
            <select
              id="bubble-size-legend-position"
              value={sizeLegendPosition}
              onChange={(event) =>
                setSizeLegendPosition(
                  event.target.value as BubbleSizeLegendPosition,
                )
              }
            >
              <option value="auto">Automatic</option>
              <option value="top_left">Top left</option>
              <option value="top_right">Top right</option>
              <option value="bottom_left">Bottom left</option>
              <option value="bottom_right">Bottom right</option>
            </select>
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-x-axis-scale">X axis scale</label>
            <select
              id="bubble-x-axis-scale"
              value={xAxisScale}
              onChange={(event) =>
                setXAxisScale(event.target.value as BubbleAxisScale)
              }
            >
              <option value="linear">Linear</option>
              <option value="log">Log</option>
            </select>
          </div>
          <div>
            <label htmlFor="bubble-y-axis-scale">Y axis scale</label>
            <select
              id="bubble-y-axis-scale"
              value={yAxisScale}
              onChange={(event) =>
                setYAxisScale(event.target.value as BubbleAxisScale)
              }
            >
              <option value="linear">Linear</option>
              <option value="log">Log</option>
            </select>
          </div>
          <div>
            <label htmlFor="bubble-x-reference-lines">X reference lines (optional)</label>
            <input
              id="bubble-x-reference-lines"
              type="text"
              value={xReferenceLines}
              placeholder="e.g. 0, 5"
              onChange={(event) => setXReferenceLines(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-y-reference-lines">Y reference lines (optional)</label>
            <input
              id="bubble-y-reference-lines"
              type="text"
              value={yReferenceLines}
              placeholder="e.g. 0, 5"
              onChange={(event) => setYReferenceLines(event.target.value)}
            />
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-x-axis-min">X axis minimum (optional)</label>
            <input
              id="bubble-x-axis-min"
              type="number"
              step="any"
              value={xAxisMin}
              placeholder="Automatic"
              onChange={(event) => setXAxisMin(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-x-axis-max">X axis maximum (optional)</label>
            <input
              id="bubble-x-axis-max"
              type="number"
              step="any"
              value={xAxisMax}
              placeholder="Automatic"
              onChange={(event) => setXAxisMax(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-y-axis-min">Y axis minimum (optional)</label>
            <input
              id="bubble-y-axis-min"
              type="number"
              step="any"
              value={yAxisMin}
              placeholder="Automatic"
              onChange={(event) => setYAxisMin(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-y-axis-max">Y axis maximum (optional)</label>
            <input
              id="bubble-y-axis-max"
              type="number"
              step="any"
              value={yAxisMax}
              placeholder="Automatic"
              onChange={(event) => setYAxisMax(event.target.value)}
            />
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-x-error-column">X error column (optional)</label>
            <select
              id="bubble-x-error-column"
              value={xErrorColumn}
              onChange={(event) => setXErrorColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-y-error-column">Y error column (optional)</label>
            <select
              id="bubble-y-error-column"
              value={yErrorColumn}
              onChange={(event) => setYErrorColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-x-error-lower-column">X error lower (optional)</label>
            <select
              id="bubble-x-error-lower-column"
              value={xErrorLowerColumn}
              onChange={(event) => setXErrorLowerColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-x-error-upper-column">X error upper (optional)</label>
            <select
              id="bubble-x-error-upper-column"
              value={xErrorUpperColumn}
              onChange={(event) => setXErrorUpperColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-y-error-lower-column">Y error lower (optional)</label>
            <select
              id="bubble-y-error-lower-column"
              value={yErrorLowerColumn}
              onChange={(event) => setYErrorLowerColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
          <div>
            <label htmlFor="bubble-y-error-upper-column">Y error upper (optional)</label>
            <select
              id="bubble-y-error-upper-column"
              value={yErrorUpperColumn}
              onChange={(event) => setYErrorUpperColumn(event.target.value)}
            >
              <option value="">None</option>
              {columns.map((_column, index) => columnOption(index))}
            </select>
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-min-size">Bubble minimum size (px)</label>
            <input
              id="bubble-min-size"
              type="number"
              min="0"
              max="200"
              step="any"
              value={bubbleMinSize}
              onChange={(event) => setBubbleMinSize(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-max-size">Bubble maximum size (px)</label>
            <input
              id="bubble-max-size"
              type="number"
              min="0"
              max="200"
              step="any"
              value={bubbleMaxSize}
              onChange={(event) => setBubbleMaxSize(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-size-range-min">Size range minimum (optional)</label>
            <input
              id="bubble-size-range-min"
              type="number"
              min="0"
              step="any"
              value={sizeRangeMin}
              placeholder="Automatic"
              onChange={(event) => setSizeRangeMin(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-size-range-max">Size range maximum (optional)</label>
            <input
              id="bubble-size-range-max"
              type="number"
              min="0"
              step="any"
              value={sizeRangeMax}
              placeholder="Automatic"
              onChange={(event) => setSizeRangeMax(event.target.value)}
            />
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-opacity">Bubble opacity</label>
            <input
              id="bubble-opacity"
              type="number"
              min="0"
              max="1"
              step="any"
              value={bubbleOpacity}
              onChange={(event) => setBubbleOpacity(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-outline-color">Outline color</label>
            <div className="color-input-row">
              <input
                id="bubble-outline-color"
                type="color"
                value={
                  isValidHexColor(bubbleOutlineColor)
                    ? bubbleOutlineColor
                    : "#000000"
                }
                onChange={(event) =>
                  setBubbleOutlineColor(event.target.value)
                }
              />
              <input
                type="text"
                aria-label="Outline color hex value"
                value={bubbleOutlineColor}
                maxLength={7}
                spellCheck={false}
                onChange={(event) =>
                  setBubbleOutlineColor(event.target.value)
                }
              />
            </div>
          </div>
          <div>
            <label htmlFor="bubble-outline-width">Outline width (px)</label>
            <input
              id="bubble-outline-width"
              type="number"
              min="0"
              max="10"
              step="any"
              value={bubbleOutlineWidth}
              onChange={(event) => setBubbleOutlineWidth(event.target.value)}
            />
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-color-column-type">Color column type</label>
            <select
              id="bubble-color-column-type"
              value={colorColumnType}
              onChange={(event) =>
                setColorColumnType(event.target.value as BubbleColorColumnType)
              }
            >
              <option value="auto">Automatic</option>
              <option value="numeric">Numeric</option>
              <option value="categorical">Categorical</option>
            </select>
          </div>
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
            <label htmlFor="bubble-color-min">Color minimum (optional)</label>
            <input
              id="bubble-color-min"
              type="number"
              step="any"
              value={colorMin}
              placeholder="Automatic"
              onChange={(event) => setColorMin(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-color-max">Color maximum (optional)</label>
            <input
              id="bubble-color-max"
              type="number"
              step="any"
              value={colorMax}
              placeholder="Automatic"
              onChange={(event) => setColorMax(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-color-midpoint">Color midpoint (optional)</label>
            <input
              id="bubble-color-midpoint"
              type="number"
              step="any"
              value={colorMidpoint}
              placeholder="Automatic"
              onChange={(event) => setColorMidpoint(event.target.value)}
            />
          </div>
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

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-category-order">Category order (optional)</label>
            <input
              id="bubble-category-order"
              type="text"
              value={categoryOrder}
              placeholder="e.g. red, blue, green"
              onChange={(event) => setCategoryOrder(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-category-colors">Category colors (optional)</label>
            <input
              id="bubble-category-colors"
              type="text"
              value={categoryColors}
              placeholder="e.g. red=#d62728, blue=#1f77b4"
              onChange={(event) => setCategoryColors(event.target.value)}
            />
          </div>
        </div>

        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bubble-label-source">Point labels</label>
            <select
              id="bubble-label-source"
              value={labelSource}
              onChange={(event) =>
                setLabelSource(event.target.value as BubbleLabelSource)
              }
            >
              <option value="none">None</option>
              <option value="column">Text column</option>
              <option value="row">Row number</option>
              <option value="case">Case label</option>
            </select>
          </div>
          {labelSource === "column" && (
            <div>
              <label htmlFor="bubble-label-column">Label column</label>
              <select
                id="bubble-label-column"
                value={labelColumn}
                onChange={(event) => setLabelColumn(event.target.value)}
              >
                <option value="">Choose column…</option>
                {columns.map((_column, index) => columnOption(index))}
              </select>
            </div>
          )}
          <div>
            <label htmlFor="bubble-label-position">Label placement</label>
            <select
              id="bubble-label-position"
              value={labelPosition}
              onChange={(event) =>
                setLabelPosition(event.target.value as BubbleLabelPosition)
              }
            >
              <option value="above">Above</option>
              <option value="right">Right</option>
              <option value="below">Below</option>
              <option value="left">Left</option>
            </select>
          </div>
          <div>
            <label htmlFor="bubble-label-overlap">Label overlap</label>
            <select
              id="bubble-label-overlap"
              value={labelOverlapMode}
              onChange={(event) =>
                setLabelOverlapMode(event.target.value as BubbleLabelOverlapMode)
              }
            >
              <option value="show">Show all</option>
              <option value="stagger">Stagger around bubbles</option>
              <option value="hide">Hide labels</option>
            </select>
          </div>
          <div>
            <label htmlFor="bubble-trend-line">Trend line</label>
            <select
              id="bubble-trend-line"
              value={trendLine}
              onChange={(event) =>
                setTrendLine(
                  event.target.value as
                    | "none"
                    | "linear"
                    | "linear_by_category",
                )
              }
            >
              <option value="none">None</option>
              <option value="linear">Linear (all points)</option>
              <option value="linear_by_category">Linear by category</option>
            </select>
          </div>
          <div>
            <label htmlFor="bubble-trend-confidence">Trend confidence level</label>
            <input
              id="bubble-trend-confidence"
              type="number"
              min="0"
              max="1"
              step="any"
              value={trendLineConfidenceLevel}
              onChange={(event) => setTrendLineConfidenceLevel(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bubble-trend-standardized-residual-threshold">
              Trend standardized residual threshold
            </label>
            <input
              id="bubble-trend-standardized-residual-threshold"
              type="number"
              min="0"
              step="any"
              value={trendLineStandardizedResidualThreshold}
              onChange={(event) =>
                setTrendLineStandardizedResidualThreshold(event.target.value)
              }
            />
          </div>
          <div>
            <label htmlFor="bubble-trend-weighted">
              <input
                id="bubble-trend-weighted"
                type="checkbox"
                checked={trendLineWeightedBySize}
                onChange={(event) => setTrendLineWeightedBySize(event.target.checked)}
              />
              Weight trend line by bubble size
            </label>
          </div>
          <div>
            <label htmlFor="bubble-trend-refit-omitted">
              <input
                id="bubble-trend-refit-omitted"
                type="checkbox"
                checked={trendLineRefitOmittingFlagged}
                onChange={(event) =>
                  setTrendLineRefitOmittingFlagged(event.target.checked)
                }
              />
              Refit trend line omitting flagged points
            </label>
          </div>
          <div>
            <label htmlFor="bubble-trend-refit-rounds">
              Refit max rounds
              <input
                id="bubble-trend-refit-rounds"
                type="number"
                min="1"
                max="10"
                value={trendLineRefitMaxRounds}
                onChange={(event) => setTrendLineRefitMaxRounds(event.target.value)}
              />
            </label>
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
      </form>)}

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
          {data.trend_line_results.length > 0 && (
            <div className="bubble-trend-results">
              <h3>Fitted trend lines</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Label</th>
                    <th>Slope</th>
                    <th>Intercept</th>
                    <th>R²</th>
                    <th>p-value</th>
                    <th>n</th>
                    <th>Slope CI</th>
                    <th>Intercept CI</th>
                  </tr>
                </thead>
                <tbody>
                  {data.trend_line_results.map((trend, index) => (
                    <tr key={index}>
                      <td>{trend.label}</td>
                      <td>{trend.slope.toFixed(4)}</td>
                      <td>{trend.intercept.toFixed(4)}</td>
                      <td>
                        {trend.r_squared === null ? "—" : trend.r_squared.toFixed(4)}
                      </td>
                      <td>
                        {trend.p_value === null ? "—" : trend.p_value.toFixed(4)}
                      </td>
                      <td>{trend.point_count}</td>
                      <td>
                        {trend.slope_ci_lower === null || trend.slope_ci_upper === null
                          ? "—"
                          : `${trend.slope_ci_lower.toFixed(4)}, ${trend.slope_ci_upper.toFixed(4)}`}
                      </td>
                      <td>
                        {trend.intercept_ci_lower === null ||
                        trend.intercept_ci_upper === null
                          ? "—"
                          : `${trend.intercept_ci_lower.toFixed(4)}, ${trend.intercept_ci_upper.toFixed(4)}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {data.trend_line_refit_comparisons.length > 0 && (
                <div className="bubble-trend-refit-comparison">
                  <h4>Refit comparison (flagged points omitted)</h4>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Label</th>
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
                      {data.trend_line_refit_comparisons.map((comparison, index) => (
                        <tr key={index}>
                          <td>{comparison.label}</td>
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
              {data.trend_line_results.map((trend, trendIndex) => (
                <div key={trendIndex} className="bubble-trend-influence">
                  <h4>{trend.label}: outlier and influence diagnostics</h4>
                  {trend.influence.available ? (
                    <>
                      <dl className="stat-grid">
                        <dt>Standardized residual threshold</dt>
                        <dd>{trend.influence.standardized_residual_threshold ?? "—"}</dd>
                        <dt>Cook's distance threshold</dt>
                        <dd>{trend.influence.cooks_distance_threshold?.toFixed(4) ?? "—"}</dd>
                        <dt>Leverage threshold</dt>
                        <dd>{trend.influence.leverage_threshold?.toFixed(4) ?? "—"}</dd>
                      </dl>
                      <div className="table-scroll">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Pair</th>
                              <th>Standardized residual</th>
                              <th>Leverage</th>
                              <th>Cook's distance</th>
                              <th>Flag</th>
                            </tr>
                          </thead>
                          <tbody>
                            {trend.influence.points.map((point, pointIndex) => (
                              <tr key={pointIndex}>
                                <td>{pointIndex + 1}</td>
                                <td>{point.standardized_residual?.toFixed(4) ?? "—"}</td>
                                <td>{point.leverage.toFixed(4)}</td>
                                <td>{point.cooks_distance?.toFixed(4) ?? "—"}</td>
                                <td>
                                  {point.standardized_residual_flagged || point.cooks_distance_flagged || point.leverage_flagged
                                    ? "Check"
                                    : ""}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <AnalysisTableExportButton
                        filenameStem={`${data.table_name}-${trend.label}-influence`}
                        columns={[
                          "Pair",
                          "Standardized residual",
                          "Leverage",
                          "Cook's distance",
                          "Flag",
                        ]}
                        rows={trend.influence.points.map((point, pointIndex) => [
                          pointIndex + 1,
                          point.standardized_residual,
                          point.leverage,
                          point.cooks_distance,
                          point.standardized_residual_flagged || point.cooks_distance_flagged || point.leverage_flagged
                            ? "Check"
                            : "",
                        ])}
                      />
                      {trend.influence.note && (
                        <p className="muted">{trend.influence.note}</p>
                      )}
                    </>
                  ) : (
                    <p className="muted">
                      Not available{trend.influence.note ? `: ${trend.influence.note}` : "."}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
          {data.influence_plot && (
            <div>
              <h3>Influence plots</h3>
              <p className="muted">
                Standardized residuals and Cook's distance against X for each fitted trend line.
              </p>
              <PlotlyChart figure={data.influence_plot} />
              <GraphExportControls
                tableId={tableId}
                figure="influence_plot"
                onExport={(params) =>
                  exportBubbleInfluenceGraph(tableId, data.params, params)
                }
              />
            </div>
          )}
        </div>
      )}
    </section>
  );
}
