import type { ColumnSpec, NWayAnovaMeansGraphParams } from "../api/client";
import {
  confidencePercentDraft,
  DEFAULT_N_WAY_ANOVA_MEANS_STYLE,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";

export const DEFAULT_N_WAY_ANOVA_MEANS_GRAPH_PARAMS: NWayAnovaMeansGraphParams = {
  analysis: {
    response_column: 0,
    factor_columns: [1, 2],
    margins: [[0]],
    confidence_level: 0.95,
    weights: "proportional",
  },
  show_comparison_brackets: false,
  bracket_by: [],
  only_significant_brackets: true,
  alpha: 0.05,
  style: DEFAULT_N_WAY_ANOVA_MEANS_STYLE,
};

export function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

export function marginOptions(factorCount: number): number[][] {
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

export function marginKeyForOption(option: number[], factorIndices: number[]): string {
  return marginColumnKey(option.map((position) => factorIndices[position]));
}

export function marginLabel(
  option: number[],
  columns: ColumnSpec[],
  factorIndices: number[],
): string {
  return option.map((position) => columnTitle(columns, factorIndices[position])).join(" x ");
}

export function retainMarginKey(key: string, factorIndices: number[]): string {
  if (!key) return "";
  const needed = key.split(",").map(Number);
  return needed.every((columnIndex) => factorIndices.includes(columnIndex)) ? key : "";
}

export interface GraphDraft {
  responseIndex: string;
  factorIndices: number[];
  selectedMarginKey: string;
  confidenceDraft: string;
  showBracketsDraft: boolean;
  bracketByColumns: number[];
  onlySignificantDraft: boolean;
  alphaDraft: string;
  styleDraft: GraphStyleDraft;
}

export function bracketByPositions(
  bracketByColumns: number[],
  margin: number[],
  factorIndices: number[],
): number[] {
  return margin.filter((position) => bracketByColumns.includes(factorIndices[position]));
}

export function retainBracketByColumns(
  bracketByColumns: number[],
  option: number[],
  factorIndices: number[],
): number[] {
  const allowed = option.map((position) => factorIndices[position]);
  return bracketByColumns.filter((columnIndex) => allowed.includes(columnIndex));
}

export function draftFromParams(params: NWayAnovaMeansGraphParams | null): GraphDraft {
  if (params === null) {
    return {
      responseIndex: "",
      factorIndices: [],
      selectedMarginKey: "",
      confidenceDraft: "95",
      showBracketsDraft: false,
      bracketByColumns: [],
      onlySignificantDraft: true,
      alphaDraft: "0.05",
      styleDraft: styleToDraft(DEFAULT_N_WAY_ANOVA_MEANS_STYLE),
    };
  }
  const factorIndices = [...params.analysis.factor_columns];
  const margin = params.analysis.margins[0];
  return {
    responseIndex: String(params.analysis.response_column),
    factorIndices,
    selectedMarginKey:
      factorIndices.length > 0 ? marginKeyForOption(margin, factorIndices) : "",
    confidenceDraft: confidencePercentDraft(params.analysis.confidence_level),
    showBracketsDraft: params.show_comparison_brackets,
    bracketByColumns: params.bracket_by.map((position) => factorIndices[position]),
    onlySignificantDraft: params.only_significant_brackets,
    alphaDraft: String(params.alpha),
    styleDraft: styleToDraft(params.style),
  };
}
