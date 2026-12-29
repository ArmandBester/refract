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
  onlySignificantDraft: boolean;
  alphaDraft: string;
  styleDraft: GraphStyleDraft;
}

export function draftFromParams(params: NWayAnovaMeansGraphParams | null): GraphDraft {
  if (params === null) {
    return {
      responseIndex: "",
      factorIndices: [],
      selectedMarginKey: "",
      confidenceDraft: "95",
      showBracketsDraft: false,
      onlySignificantDraft: true,
      alphaDraft: "0.05",
      styleDraft: styleToDraft(DEFAULT_N_WAY_ANOVA_MEANS_STYLE),
    };
  }
  const factorIndices = [...params.analysis.factor_columns];
  return {
    responseIndex: String(params.analysis.response_column),
    factorIndices,
    selectedMarginKey:
      factorIndices.length > 0
        ? marginKeyForOption(params.analysis.margins[0], factorIndices)
        : "",
    confidenceDraft: confidencePercentDraft(params.analysis.confidence_level),
    showBracketsDraft: params.show_comparison_brackets,
    onlySignificantDraft: params.only_significant_brackets,
    alphaDraft: String(params.alpha),
    styleDraft: styleToDraft(params.style),
  };
}
