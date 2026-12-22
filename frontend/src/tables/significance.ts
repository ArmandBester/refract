import type { SignificanceBracket } from "../api/client";

export interface ComparisonLike {
  group_a_index: number;
  group_b_index: number;
  group_a_title?: string;
  group_b_title?: string;
  available?: boolean;
  p_value?: number | null;
  adjusted_p_value?: number | null;
  rejected?: boolean | null;
}

export interface AnalysisWithComparisons {
  params?: { alpha?: number };
  comparisons: ComparisonLike[];
}

export const ANALYSIS_LABELS: Record<string, string> = {
  "multiple-t": "Multiple t tests",
  "tukey-hsd": "Tukey HSD",
  "games-howell": "Games-Howell",
  "tamhane-t2": "Tamhane T2",
  "fisher-lsd": "Fisher LSD",
  dunnett: "Dunnett",
  "dunn-posthoc": "Dunn post-hoc",
  nemenyi: "Nemenyi",
};

function isComparisonLike(value: unknown): value is ComparisonLike {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.group_a_index === "number" &&
    typeof record.group_b_index === "number"
  );
}

export function isAnalysisWithComparisons(
  value: unknown,
): value is AnalysisWithComparisons {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  if (!Array.isArray(record.comparisons)) return false;
  return record.comparisons.every(isComparisonLike);
}

export function comparisonPValue(comparison: ComparisonLike): number | null {
  const adjusted = comparison.adjusted_p_value;
  if (typeof adjusted === "number" && Number.isFinite(adjusted)) return adjusted;
  const raw = comparison.p_value;
  if (typeof raw === "number" && Number.isFinite(raw)) return raw;
  return null;
}

export function starsForPValue(pValue: number, alpha: number): string {
  if (!Number.isFinite(pValue) || pValue < 0 || pValue > 1) return "ns";
  if (pValue >= alpha) return "ns";
  if (pValue < 0.0001) return "****";
  if (pValue < 0.001) return "***";
  if (pValue < 0.01) return "**";
  return "*";
}

export function bracketPairKey(
  bracket: Pick<SignificanceBracket, "group_a_index" | "group_b_index">,
): string {
  const first = Math.min(bracket.group_a_index, bracket.group_b_index);
  const second = Math.max(bracket.group_a_index, bracket.group_b_index);
  return `${first}:${second}`;
}

export function bracketsFromComparisons(
  comparisons: ComparisonLike[],
  alpha: number,
  maxGroups: number,
  onlySignificant: boolean,
): SignificanceBracket[] {
  const brackets: SignificanceBracket[] = [];
  const seen = new Set<string>();
  for (const comparison of comparisons) {
    if (comparison.available === false) continue;
    const pValue = comparisonPValue(comparison);
    if (pValue === null) continue;
    if (onlySignificant && pValue >= alpha) continue;
    const a = comparison.group_a_index;
    const b = comparison.group_b_index;
    if (!Number.isInteger(a) || !Number.isInteger(b) || a === b) continue;
    if (a < 0 || b < 0 || a >= maxGroups || b >= maxGroups) continue;
    const key = bracketPairKey({ group_a_index: a, group_b_index: b });
    if (seen.has(key)) continue;
    seen.add(key);
    brackets.push({
      group_a_index: a,
      group_b_index: b,
      label: starsForPValue(pValue, alpha),
      p_value: pValue,
    });
  }
  return brackets;
}
