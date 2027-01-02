import {
  ApiError,
  type AucGraphStyle,
  type BlandAltmanGraphStyle,
  type BubbleGraphStyle,
  type ContingencyGraphStyle,
  type GraphPointShape,
  type GraphStyle,
  type PieGraphStyle,
  type RocGraphStyle,
  type SurvivalGraphStyle,
  type VolcanoGraphStyle,
  type XyGraphStyle,
  type XySeriesStyle,
} from "../api/client";

export const POINT_SHAPES: { value: GraphPointShape; label: string }[] = [
  { value: "circle", label: "Circle" },
  { value: "square", label: "Square" },
  { value: "diamond", label: "Diamond" },
  { value: "triangle-up", label: "Triangle up" },
  { value: "cross", label: "Cross" },
];

const BASE_STYLE: GraphStyle = {
  color: "#2f6f9f",
  background_color: "#ffffff",
  font_family: 'system-ui, -apple-system, "Segoe UI", sans-serif',
  font_size: 14,
  title: "",
  x_axis_title: "Columns",
  y_axis_title: "Value",
  point_shape: "circle",
  point_size: 9,
};

export const DEFAULT_COLUMN_STYLE: GraphStyle = { ...BASE_STYLE };

export const DEFAULT_XY_STYLE: XyGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "X",
  y_axis_title: "Y",
  line_width: 2,
  series_styles: [],
};

export const DEFAULT_GROUPED_STYLE: GraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "Groups",
};

export const DEFAULT_VOLCANO_STYLE: VolcanoGraphStyle = {
  ...BASE_STYLE,
  color: "#b23a48",
  x_axis_title: "Effect size",
  y_axis_title: "-log10(p-value)",
  down_color: "#2f6f9f",
  non_significant_color: "#9aa5b1",
};

export const DEFAULT_CONTINGENCY_STYLE: ContingencyGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "Rows",
  y_axis_title: "Count",
  series_colors: [],
};

export const DEFAULT_SURVIVAL_STYLE: SurvivalGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "Time",
  y_axis_title: "Survival probability",
  line_width: 2,
  censor_tick_size: 0.02,
  series_colors: [],
};

export const DEFAULT_PIE_COLORS = [
  "#2f6f9f",
  "#b23a48",
  "#3f8f5f",
  "#d18b2c",
  "#6f5f9f",
  "#2f9f9f",
  "#9f5f2f",
  "#5f7f3f",
  "#9f2f7f",
  "#7f7f3f",
];

export const DEFAULT_ROC_STYLE: RocGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "1 - specificity",
  y_axis_title: "Sensitivity",
  line_width: 2,
};

export const DEFAULT_AUC_STYLE: AucGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "X",
  y_axis_title: "Y",
  line_width: 2,
  fill_color: "rgba(31, 119, 180, 0.2)",
};

export const DEFAULT_BLAND_ALTMAN_STYLE: BlandAltmanGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "Mean of measurements",
  y_axis_title: "Difference (Y - X)",
  line_width: 2,
};

export const DEFAULT_BUBBLE_STYLE: BubbleGraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "X",
  y_axis_title: "Y",
};

export const DEFAULT_N_WAY_ANOVA_MEANS_STYLE: GraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "Levels",
  y_axis_title: "Adjusted mean",
};

export const DEFAULT_PIE_STYLE: PieGraphStyle = {
  ...BASE_STYLE,
  series_colors: [...DEFAULT_PIE_COLORS],
};

export interface XySeriesStyleDraft {
  color: string;
  point_shape: GraphPointShape;
}

export interface GraphStyleDraft {
  color: string;
  background_color: string;
  font_family: string;
  font_size: string;
  title: string;
  x_axis_title: string;
  y_axis_title: string;
  point_shape: GraphPointShape;
  point_size: string;
  line_width: string;
}

type StyleParseResult<T> =
  | { style: T; error: null }
  | { style: null; error: string };

const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;
const TEXT_LIMIT = 200;

export function isValidHexColor(value: string): boolean {
  return HEX_COLOR.test(value);
}

export function styleToDraft(style: GraphStyle | XyGraphStyle): GraphStyleDraft {
  return {
    color: style.color,
    background_color: style.background_color,
    font_family: style.font_family,
    font_size: String(style.font_size),
    title: style.title,
    x_axis_title: style.x_axis_title,
    y_axis_title: style.y_axis_title,
    point_shape: style.point_shape,
    point_size: String(style.point_size),
    line_width: "line_width" in style ? String(style.line_width) : "2",
  };
}

function parseNumber(
  value: string,
  min: number,
  max: number,
): number | null {
  if (value.trim() === "") return null;
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || parsed < min || parsed > max) return null;
  return parsed;
}

function checkText(value: string, label: string): string | null {
  if (value.length > TEXT_LIMIT) {
    return `${label} must be ${TEXT_LIMIT} characters or fewer.`;
  }
  return null;
}

function parseBaseStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<GraphStyle> {
  if (!isValidHexColor(draft.color)) {
    return {
      style: null,
      error: "Color must be a six-digit hex color like #2f6f9f.",
    };
  }
  if (!isValidHexColor(draft.background_color)) {
    return {
      style: null,
      error: "Background color must be a six-digit hex color like #ffffff.",
    };
  }
  const fields: [string, string][] = [
    [draft.font_family, "Font family"],
    [draft.title, "Title"],
    [draft.x_axis_title, "X-axis title"],
    [draft.y_axis_title, "Y-axis title"],
  ];
  for (const [value, label] of fields) {
    const error = checkText(value, label);
    if (error !== null) return { style: null, error };
  }
  const fontSize = parseNumber(draft.font_size, 6, 72);
  if (fontSize === null) {
    return { style: null, error: "Font size must be between 6 and 72." };
  }
  const pointSize = parseNumber(draft.point_size, 1, 50);
  if (pointSize === null) {
    return { style: null, error: "Point size must be between 1 and 50." };
  }
  return {
    style: {
      color: draft.color,
      background_color: draft.background_color,
      font_family: draft.font_family,
      font_size: fontSize,
      title: draft.title,
      x_axis_title: draft.x_axis_title,
      y_axis_title: draft.y_axis_title,
      point_shape: draft.point_shape,
      point_size: pointSize,
    },
    error: null,
  };
}

export function parseGraphStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<GraphStyle> {
  return parseBaseStyleDraft(draft);
}

export function parseXyGraphStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<XyGraphStyle> {
  const base = parseBaseStyleDraft(draft);
  if (base.error !== null) return base;
  const lineWidth = parseNumber(draft.line_width, 0.5, 10);
  if (lineWidth === null) {
    return { style: null, error: "Line width must be between 0.5 and 10." };
  }
  return {
    style: { ...base.style, line_width: lineWidth, series_styles: [] },
    error: null,
  };
}

export function parseRocGraphStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<RocGraphStyle> {
  const base = parseBaseStyleDraft(draft);
  if (base.error !== null) return base;
  const lineWidth = parseNumber(draft.line_width, 0.5, 10);
  if (lineWidth === null) {
    return { style: null, error: "Line width must be between 0.5 and 10." };
  }
  return {
    style: { ...base.style, line_width: lineWidth },
    error: null,
  };
}

export function parseAucGraphStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<AucGraphStyle> {
  const base = parseBaseStyleDraft(draft);
  if (base.error !== null) return base;
  const lineWidth = parseNumber(draft.line_width, 0.5, 10);
  if (lineWidth === null) {
    return { style: null, error: "Line width must be between 0.5 and 10." };
  }
  return {
    style: { ...base.style, line_width: lineWidth, fill_color: "rgba(31, 119, 180, 0.2)" },
    error: null,
  };
}

export function parseBlandAltmanGraphStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<BlandAltmanGraphStyle> {
  const base = parseBaseStyleDraft(draft);
  if (base.error !== null) return base;
  const lineWidth = parseNumber(draft.line_width, 0.5, 10);
  if (lineWidth === null) {
    return { style: null, error: "Line width must be between 0.5 and 10." };
  }
  return {
    style: { ...base.style, line_width: lineWidth },
    error: null,
  };
}

export function parseSurvivalGraphStyleDraft(
  draft: GraphStyleDraft,
): StyleParseResult<SurvivalGraphStyle> {
  const base = parseBaseStyleDraft(draft);
  if (base.error !== null) return base;
  const lineWidth = parseNumber(draft.line_width, 0.5, 10);
  if (lineWidth === null) {
    return { style: null, error: "Line width must be between 0.5 and 10." };
  }
  return {
    style: {
      ...base.style,
      line_width: lineWidth,
      censor_tick_size: DEFAULT_SURVIVAL_STYLE.censor_tick_size,
      series_colors: [],
    },
    error: null,
  };
}

export function parseXySeriesStyleDrafts(
  drafts: XySeriesStyleDraft[],
): { styles: XySeriesStyle[]; error: null } | { styles: null; error: string } {
  if (drafts.length > 50) {
    return {
      styles: null,
      error: "Per-series styles must have 50 entries or fewer.",
    };
  }
  for (const [index, draft] of drafts.entries()) {
    if (!isValidHexColor(draft.color)) {
      return {
        styles: null,
        error: `Series ${index + 1} color must be a six-digit hex color like #2f6f9f.`,
      };
    }
  }
  return {
    styles: drafts.map((draft) => ({
      color: draft.color,
      point_shape: draft.point_shape,
    })),
    error: null,
  };
}

export interface GraphNoteItem {
  title: string;
  available: boolean;
  note: string | null;
  notes: string[];
}

export function errorMessage(
  error: unknown,
  fallback = "The graph could not be generated.",
): string {
  if (error instanceof ApiError) return error.message;
  return fallback;
}

export function confidencePercentDraft(confidenceLevel: number): string {
  return String(Number((confidenceLevel * 100).toPrecision(12)));
}

export function formatPercent(value: number): string {
  return `${Number((value * 100).toPrecision(6))}%`;
}

export function errorBarLabel(
  errorBar: "none" | "sd" | "sem" | "ci",
): string {
  if (errorBar === "none") return "none";
  if (errorBar === "sd") return "SD";
  if (errorBar === "sem") return "SEM";
  return "confidence interval";
}

export function collectGraphNotes(
  tableNotes: string[],
  items: GraphNoteItem[],
): string[] {
  return Array.from(
    new Set([
      ...tableNotes,
      ...items
        .filter((item) => !item.available)
        .map((item) => `${item.title}: ${item.note ?? "Not available"}`),
      ...items.flatMap((item) =>
        item.notes.map((note) => `${item.title}: ${note}`),
      ),
    ]),
  );
}
