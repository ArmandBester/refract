import { ApiError, type GraphStyle, type XyGraphStyle } from "../api/client";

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
};

export const DEFAULT_GROUPED_STYLE: GraphStyle = {
  ...BASE_STYLE,
  x_axis_title: "Groups",
};

export interface GraphNoteItem {
  title: string;
  available: boolean;
  note: string | null;
  notes: string[];
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The graph could not be generated.";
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
