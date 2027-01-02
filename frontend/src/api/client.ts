import type { Data, Layout } from "plotly.js-dist-min";

import { runAnalysisJob } from "./analysisJobs";
import { ApiError, apiFetch } from "./http";

export { ApiError } from "./http";

export interface User {
  id: number;
  username: string;
  created_at: string;
}

export interface AuthMe {
  mode: "single_user" | "multi_user";
  user: User;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export type TableKind =
  | "column"
  | "xy"
  | "grouped"
  | "contingency"
  | "survival"
  | "parts_of_whole"
  | "multiple_variables";
export type ColumnRole =
  | "x"
  | "y"
  | "value"
  | "label"
  | "time"
  | "event"
  | "group"
  | "covariate";
export type DelimiterChoice = "auto" | "," | "\t" | ";";

export interface ColumnSpec {
  title: string;
  role: ColumnRole;
  group: string | null;
  formula?: string | null;
}

export type TableEntryMode = "raw" | "summary";
export type SummarySdKind = "sd" | "sem";

export interface TableSummary {
  id: number;
  project_id: number;
  name: string;
  kind: TableKind;
  entry_mode: TableEntryMode;
  summary_sd_kind: SummarySdKind | null;
  column_count: number;
  row_count: number;
  created_at: string;
  updated_at: string;
}

export interface TableData {
  id: number;
  project_id: number;
  name: string;
  kind: TableKind;
  entry_mode: TableEntryMode;
  summary_sd_kind: SummarySdKind | null;
  columns: ColumnSpec[];
  rows: (string | null)[][];
  created_at: string;
  updated_at: string;
}

export interface CellUpdate {
  row: number;
  col: number;
  value: string | null;
}

export function getMe(): Promise<AuthMe> {
  return apiFetch<AuthMe>("/api/auth/me");
}

export function register(username: string, password: string): Promise<User> {
  return apiFetch<User>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function login(username: string, password: string): Promise<User> {
  return apiFetch<User>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function logout(): Promise<void> {
  return apiFetch<void>("/api/auth/logout", { method: "POST" });
}

export function listProjects(): Promise<Project[]> {
  return apiFetch<Project[]>("/api/projects");
}

export function getProject(id: string): Promise<Project> {
  return apiFetch<Project>(`/api/projects/${id}`);
}

export function createProject(name: string, description: string): Promise<Project> {
  return apiFetch<Project>("/api/projects", {
    method: "POST",
    body: JSON.stringify({ name, description }),
  });
}

export function updateProject(
  id: number,
  payload: { name?: string; description?: string },
): Promise<Project> {
  return apiFetch<Project>(`/api/projects/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteProject(id: number): Promise<void> {
  return apiFetch<void>(`/api/projects/${id}`, { method: "DELETE" });
}

export function downloadProjectBundle(
  id: number | string,
): Promise<GraphExportFile> {
  return apiFetchFile(`/api/projects/${id}/bundle`, { method: "GET" }, "project-bundle.zip");
}

export interface ProjectBundleValidationResult {
  valid: boolean;
  project_name: string;
  table_count: number;
  equation_count: number;
  analysis_count: number;
  layout_count: number;
}

export function importProjectBundle(
  contentBase64: string,
  dryRun = false,
): Promise<Project | ProjectBundleValidationResult> {
  return apiFetch<Project | ProjectBundleValidationResult>("/api/projects/import-bundle", {
    method: "POST",
    body: JSON.stringify({ content_base64: contentBase64, dry_run: dryRun }),
  });
}

export interface SavedCustomEquation {
  id: number;
  project_id: number;
  name: string;
  expression: string;
  parameters: string[];
  created_at: string;
  updated_at: string;
}

export interface SavedCustomEquationPayload {
  name: string;
  expression: string;
  parameters: string[];
}

export function listSavedCustomEquations(
  projectId: number | string,
): Promise<SavedCustomEquation[]> {
  return apiFetch<SavedCustomEquation[]>(
    `/api/projects/${projectId}/custom-equations`,
  );
}

export function createSavedCustomEquation(
  projectId: number,
  payload: SavedCustomEquationPayload,
): Promise<SavedCustomEquation> {
  return apiFetch<SavedCustomEquation>(
    `/api/projects/${projectId}/custom-equations`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function updateSavedCustomEquation(
  id: number,
  payload: Partial<SavedCustomEquationPayload>,
): Promise<SavedCustomEquation> {
  return apiFetch<SavedCustomEquation>(`/api/custom-equations/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteSavedCustomEquation(id: number): Promise<void> {
  return apiFetch<void>(`/api/custom-equations/${id}`, { method: "DELETE" });
}

export function listTables(projectId: number | string): Promise<TableSummary[]> {
  return apiFetch<TableSummary[]>(`/api/projects/${projectId}/tables`);
}

export function createTable(
  projectId: number,
  name: string,
  kind: TableKind,
  entryMode: TableEntryMode = "raw",
  summarySdKind: SummarySdKind | null = null,
): Promise<TableData> {
  return apiFetch<TableData>(`/api/projects/${projectId}/tables`, {
    method: "POST",
    body: JSON.stringify({ name, kind, entry_mode: entryMode, summary_sd_kind: summarySdKind }),
  });
}

export function importTable(
  projectId: number,
  payload: {
    name: string;
    kind: TableKind;
    entry_mode?: TableEntryMode;
    summary_sd_kind?: SummarySdKind | null;
    csv_text: string;
    has_header: boolean;
    delimiter: DelimiterChoice;
  },
): Promise<TableData> {
  return apiFetch<TableData>(`/api/projects/${projectId}/tables/import`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface ColumnInference {
  index: number;
  title: string;
  is_numeric: boolean;
  non_null_count: number;
  distinct_count: number;
}

export interface TableImportPreview {
  filename: string;
  titles: string[];
  rows: Array<Array<string | null>>;
  inferred: ColumnInference[];
}

export function previewTableImport(
  projectId: number,
  payload: {
    filename: string;
    content_base64: string;
    has_header: boolean;
    delimiter: DelimiterChoice;
  },
): Promise<TableImportPreview> {
  return apiFetch<TableImportPreview>(
    `/api/projects/${projectId}/tables/import/preview`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export function importTableFile(
  projectId: number,
  payload: {
    name: string;
    kind: TableKind;
    entry_mode?: TableEntryMode;
    summary_sd_kind?: SummarySdKind | null;
    filename: string;
    content_base64: string;
    has_header: boolean;
    delimiter: DelimiterChoice;
    columns?: ColumnSpec[];
  },
): Promise<TableData> {
  return apiFetch<TableData>(`/api/projects/${projectId}/tables/import/file`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getTable(id: number | string): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${id}`);
}

export function updateTable(
  id: number,
  payload: {
    name?: string;
    entry_mode?: TableEntryMode;
    summary_sd_kind?: SummarySdKind | null;
    columns?: ColumnSpec[];
    rows?: (string | null)[][];
  },
): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function updateCells(
  id: number,
  updates: CellUpdate[],
): Promise<{ applied: number; updated_at: string }> {
  return apiFetch<{ applied: number; updated_at: string }>(`/api/tables/${id}/cells`, {
    method: "PATCH",
    body: JSON.stringify({ updates }),
  });
}

export type TableSubsetOperator =
  | "equals"
  | "not_equals"
  | "less_than"
  | "less_than_or_equal"
  | "greater_than"
  | "greater_than_or_equal"
  | "contains";

export interface TableRowSelection {
  mode: "all" | "range" | "indices";
  row_start?: number | null;
  row_end?: number | null;
  row_indices?: number[] | null;
}

export interface TableSubsetCondition {
  column_index: number;
  operator: TableSubsetOperator;
  value: string;
}

export interface TableSubsetParams {
  name: string;
  column_indices: number[];
  row_selection: TableRowSelection;
  conditions: TableSubsetCondition[];
}

export function createTableSubset(
  tableId: number | string,
  params: TableSubsetParams,
): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${tableId}/subset`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface TableReshapeColumn {
  source_column_index: number;
  title: string;
  role: ColumnRole;
  group: string | null;
}

export interface TableReshapeParams {
  name: string;
  target_kind: TableKind;
  columns: TableReshapeColumn[];
}

export function createTableReshape(
  tableId: number | string,
  params: TableReshapeParams,
): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${tableId}/reshape`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface WideToLongValueColumn {
  source_column_index: number;
  label: string;
}

export interface TableWideToLongParams {
  name: string;
  key_column_indices: number[];
  value_columns: WideToLongValueColumn[];
  name_column_title: string;
  value_column_title: string;
}

export function createTableWideToLong(
  tableId: number | string,
  params: TableWideToLongParams,
): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${tableId}/wide-to-long`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface TableLongToWideParams {
  name: string;
  key_column_indices: number[];
  name_column_index: number;
  value_column_index: number;
}

export function createTableLongToWide(
  tableId: number | string,
  params: TableLongToWideParams,
): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${tableId}/long-to-wide`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function deleteTable(id: number): Promise<void> {
  return apiFetch<void>(`/api/tables/${id}`, { method: "DELETE" });
}

export interface DescriptiveParams {
  confidence_level: number;
  frequency_bins: number;
  alpha: number;
}

export interface NormalityTest {
  available: boolean;
  statistic: number | null;
  p_value: number | null;
  note: string | null;
}

export interface CriticalValue {
  significance: number;
  value: number;
}

export interface AndersonDarlingResult {
  available: boolean;
  statistic: number | null;
  critical_values: CriticalValue[];
  note: string | null;
}

export interface GrubbsResult {
  available: boolean;
  statistic: number | null;
  alpha: number;
  critical_value: number | null;
  p_value: number | null;
  is_outlier: boolean | null;
  row_index: number | null;
  value: number | null;
  note: string | null;
}

export interface FrequencyBin {
  lower: number;
  upper: number;
  count: number;
}

export interface QQPoint {
  theoretical: number;
  sample: number;
}

export interface ColumnStats {
  column_index: number;
  title: string;
  n: number;
  missing: number;
  non_numeric: number;
  min: number | null;
  q1: number | null;
  median: number | null;
  q3: number | null;
  max: number | null;
  mean: number | null;
  sd: number | null;
  sem: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  cv_percent: number | null;
  skewness: number | null;
  kurtosis: number | null;
  geometric_mean: number | null;
  frequency: FrequencyBin[];
  qq: QQPoint[];
  shapiro_wilk: NormalityTest;
  d_agostino_k2: NormalityTest;
  anderson_darling: AndersonDarlingResult;
  kolmogorov_smirnov: NormalityTest;
  grubbs: GrubbsResult;
  notes: string[];
}

export type CheckStatus = "passed" | "warning" | "failed" | "not_applicable";

export interface AssumptionCheck {
  name: string;
  status: CheckStatus;
  detail: string;
}

export interface DescriptiveResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: DescriptiveParams;
  columns: ColumnStats[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeDescriptive(
  tableId: number | string,
  params: DescriptiveParams,
): Promise<DescriptiveResult> {
  return runAnalysisJob<DescriptiveResult>(tableId, "descriptive", params);
}

export interface ContingencyParams {
  alpha: number;
  yates_correction: boolean;
  confidence_level: number;
}

export interface ChiSquareResult {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  yates_correction: boolean;
  note: string | null;
}

export interface FisherExactResult {
  available: boolean;
  p_value: number | null;
  alternative: string;
  note: string | null;
}

export interface EffectEstimate {
  available: boolean;
  estimate: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  method: string;
  note: string | null;
}

export interface ContingencyResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: ContingencyParams;
  row_labels: string[];
  column_labels: string[];
  counts: number[][];
  row_totals: number[];
  column_totals: number[];
  grand_total: number;
  expected: number[][] | null;
  chi_square: ChiSquareResult;
  fisher_exact: FisherExactResult;
  odds_ratio: EffectEstimate;
  relative_risk: EffectEstimate;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeContingency(
  tableId: number | string,
  params: ContingencyParams,
): Promise<ContingencyResult> {
  return runAnalysisJob<ContingencyResult>(tableId, "contingency", params);
}

export interface SurvivalParams {
  alpha: number;
  confidence_level: number;
  trend_scores: Record<string, number> | null;
}

export interface SurvivalRows {
  total_rows: number;
  subjects: number;
  groups: number;
  events: number;
  censored: number;
  missing_rows: number;
  zero_time_rows: number;
}

export interface KaplanMeierPoint {
  time: number;
  n_at_risk: number;
  events: number;
  censored: number;
  survival: number;
  standard_error: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
}

export interface KaplanMeierCurve {
  group: string;
  subjects: number;
  events: number;
  censored: number;
  median_survival: number | null;
  median_ci_lower: number | null;
  median_ci_upper: number | null;
  rmst: number;
  points: KaplanMeierPoint[];
}

export interface LogRankGroup {
  group: string;
  subjects: number;
  events: number;
  expected_events: number;
}

export interface LogRankResult {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  groups: LogRankGroup[];
  note: string | null;
}

export interface LogRankTrendResult {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  scores: Record<string, number>;
  note: string | null;
}

export interface SurvivalResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: SurvivalParams;
  rows: SurvivalRows;
  curves: KaplanMeierCurve[];
  log_rank: LogRankResult;
  log_rank_trend: LogRankTrendResult;
  notes: string[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeSurvival(
  tableId: number | string,
  params: SurvivalParams,
): Promise<SurvivalResult> {
  return runAnalysisJob<SurvivalResult>(tableId, "survival", params);
}

export type PartsOfWholeParams = Record<string, never>;

export interface PartsOfWholeRows {
  total_rows: number;
  used_rows: number;
  ignored_rows: number;
}

export interface PartsOfWholeSlice {
  label: string;
  value: number;
  proportion: number | null;
  percent: number | null;
}

export interface PartsOfWholeResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: PartsOfWholeParams;
  available: boolean;
  total: number;
  rows: PartsOfWholeRows;
  slices: PartsOfWholeSlice[];
  notes: string[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computePartsOfWhole(
  tableId: number | string,
  params: PartsOfWholeParams,
): Promise<PartsOfWholeResult> {
  return runAnalysisJob<PartsOfWholeResult>(tableId, "parts-of-whole", params);
}

export interface RocParams {
  positive_group: number;
  negative_group: number;
  alpha: number;
  confidence_level: number;
}

export interface RocGroup {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
}

export interface RocPoint {
  threshold: number | null;
  sensitivity: number;
  specificity: number;
}

export interface RocResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RocParams;
  groups: RocGroup[];
  negative_group: RocGroup;
  positive_group: RocGroup;
  available: boolean;
  auc: number | null;
  standard_error: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  z: number | null;
  p_value: number | null;
  points: RocPoint[];
  notes: string[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRoc(
  tableId: number | string,
  params: RocParams,
): Promise<RocResult> {
  return runAnalysisJob<RocResult>(tableId, "roc", params);
}

export interface BlandAltmanParams {
  confidence_level: number;
  alpha: number;
}

export interface AreaUnderCurveParams {
  baseline: number;
  x_from: number | null;
  x_to: number | null;
  interpolate_boundaries: boolean;
  normalize: boolean;
  bootstrap_replicates: number;
  bootstrap_seed: number;
  confidence_level: number;
}

export interface AreaUnderCurveYResult {
  column_index: number;
  title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  auc: number;
  auc_ci_lower: number | null;
  auc_ci_upper: number | null;
  auc_p_value: number | null;
  normalized_auc: number | null;
}

export interface AreaUnderCurveResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: AreaUnderCurveParams;
  x_column_index: number;
  x_column_title: string;
  y_results: AreaUnderCurveYResult[];
  checks: AssumptionCheck[];
  summary: string;
}

export interface BlandAltmanPoint {
  row_index: number;
  mean: number;
  difference: number;
}

export interface BlandAltmanResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: BlandAltmanParams;
  x_column_index: number;
  x_column_title: string;
  y_column_index: number;
  y_column_title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  available: boolean;
  bias: number | null;
  sd_differences: number | null;
  bias_standard_error: number | null;
  bias_ci_lower: number | null;
  bias_ci_upper: number | null;
  bias_t: number | null;
  bias_df: number | null;
  bias_p_value: number | null;
  lower_loa: number | null;
  upper_loa: number | null;
  lower_loa_ci_lower: number | null;
  lower_loa_ci_upper: number | null;
  upper_loa_ci_lower: number | null;
  upper_loa_ci_upper: number | null;
  proportional_available: boolean;
  proportional_slope: number | null;
  proportional_intercept: number | null;
  proportional_slope_standard_error: number | null;
  proportional_slope_ci_lower: number | null;
  proportional_slope_ci_upper: number | null;
  proportional_t: number | null;
  proportional_df: number | null;
  proportional_p_value: number | null;
  points: BlandAltmanPoint[];
  notes: string[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeBlandAltman(
  tableId: number | string,
  params: BlandAltmanParams,
): Promise<BlandAltmanResult> {
  return runAnalysisJob<BlandAltmanResult>(tableId, "bland-altman", params);
}

export function computeAreaUnderCurve(
  tableId: number | string,
  params: AreaUnderCurveParams,
): Promise<AreaUnderCurveResult> {
  return runAnalysisJob<AreaUnderCurveResult>(tableId, "area-under-curve", params);
}

export type CoxTies = "efron" | "breslow";

export interface CoxParams {
  alpha: number;
  confidence_level: number;
  ties: CoxTies;
}

export interface CoxPredictor {
  column: string;
  role: "group" | "covariate";
  coding: "categorical" | "numeric";
  levels: string[];
  reference_level: string | null;
}

export interface CoxCoefficient {
  term: string;
  column: string;
  role: "group" | "covariate";
  level: string | null;
  reference_level: string | null;
  coefficient: number;
  standard_error: number;
  z: number;
  p_value: number;
  hazard_ratio: number;
  ci_lower: number;
  ci_upper: number;
}

export interface CoxOverall {
  statistic: number | null;
  df: number | null;
  p_value: number | null;
}

export interface CoxPhTerm {
  term: string;
  statistic: number;
  df: number;
  p_value: number;
}

export interface CoxPhTestResult {
  available: boolean;
  terms: CoxPhTerm[];
  global_statistic: number | null;
  global_df: number | null;
  global_p_value: number | null;
  note: string | null;
}

export interface CoxResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: CoxParams;
  available: boolean;
  note: string | null;
  n_subjects: number;
  n_events: number;
  n_excluded: number;
  predictors: CoxPredictor[];
  coefficients: CoxCoefficient[];
  log_likelihood: number | null;
  null_log_likelihood: number | null;
  aic: number | null;
  overall: CoxOverall;
  ph_test: CoxPhTestResult;
  notes: string[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeCox(
  tableId: number | string,
  params: CoxParams,
): Promise<CoxResult> {
  return runAnalysisJob<CoxResult>(tableId, "cox", params);
}

export type OneSampleTest = "t" | "wilcoxon";
export type Alternative = "two-sided" | "less" | "greater";
export type TestMethod = "exact" | "normal_approximation";

export interface OneSampleParams {
  test: OneSampleTest;
  null_value: number;
  alternative: Alternative;
  confidence_level: number;
  alpha: number;
  continuity_correction: boolean;
}

export interface TTestResult {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  mean_difference: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  note: string | null;
}

export interface WilcoxonResult {
  available: boolean;
  statistic: number | null;
  p_value: number | null;
  method: TestMethod | null;
  z: number | null;
  effect_size: number | null;
  pseudo_median: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  ci_method: TestMethod | null;
  achieved_confidence_level: number | null;
  zeros: number;
  ties: boolean;
  n_used: number;
  note: string | null;
}

export interface OneSampleColumnResult {
  column_index: number;
  title: string;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  t_test: TTestResult | null;
  wilcoxon: WilcoxonResult | null;
  notes: string[];
}

export interface OneSampleResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: OneSampleParams;
  columns: OneSampleColumnResult[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeOneSample(
  tableId: number | string,
  params: OneSampleParams,
): Promise<OneSampleResult> {
  return runAnalysisJob<OneSampleResult>(tableId, "one-sample", params);
}

export type TwoGroupTest =
  | "student_t"
  | "welch_t"
  | "paired_t"
  | "mann_whitney"
  | "wilcoxon"
  | "ks";
export type TwoGroupMethod = "exact" | "normal_approximation" | "asymptotic";

export interface TwoGroupParams {
  test: TwoGroupTest;
  group_a: number;
  group_b: number;
  alternative: Alternative;
  confidence_level: number;
  alpha: number;
  continuity_correction: boolean;
}

export interface GroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface GroupSummaryResult {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface PairedResult {
  total_rows: number;
  pairs_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
  mean_difference: number | null;
  sd_difference: number | null;
  median_difference: number | null;
  normality: NormalityTest;
}

export interface TwoGroupTestResult {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  estimate: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  ci_method: TwoGroupMethod | null;
  achieved_confidence_level: number | null;
  effect_size: number | null;
  method: TwoGroupMethod | null;
  z: number | null;
  zeros: number;
  ties: boolean;
  n_used: number | null;
  note: string | null;
}

export interface TwoGroupResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: TwoGroupParams;
  groups: GroupOption[];
  group_a: GroupSummaryResult;
  group_b: GroupSummaryResult;
  paired: PairedResult | null;
  test: TwoGroupTestResult;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeTwoGroup(
  tableId: number | string,
  params: TwoGroupParams,
): Promise<TwoGroupResult> {
  return runAnalysisJob<TwoGroupResult>(tableId, "two-group", params);
}


export type MultipleTTest = "student_t" | "welch_t";
export type ComparisonMode = "all_pairs" | "vs_control";
export type MultipleTAdjustment =
  | "benjamini_hochberg"
  | "benjamini_krieger_yekutieli"
  | "bonferroni";

export interface MultipleTParams {
  test: MultipleTTest;
  comparison_mode: ComparisonMode;
  control_group: number;
  alternative: Alternative;
  confidence_level: number;
  alpha: number;
  adjustment: MultipleTAdjustment;
}

export interface MultipleTGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface MultipleTGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface MultipleTComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  adjusted_p_value: number | null;
  estimate: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  raw_rejected: boolean | null;
  rejected: boolean | null;
  note: string | null;
}

export interface MultipleTAdjustmentResult {
  method: MultipleTAdjustment;
  total_comparisons: number;
  family_size: number;
  raw_rejections: number;
  adjusted_rejections: number;
}

export interface MultipleTResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: MultipleTParams;
  groups: MultipleTGroupOption[];
  group_summaries: MultipleTGroupSummary[];
  comparisons: MultipleTComparison[];
  adjustment: MultipleTAdjustmentResult;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeMultipleT(
  tableId: number | string,
  params: MultipleTParams,
): Promise<MultipleTResult> {
  return runAnalysisJob<MultipleTResult>(tableId, "multiple-t-tests", params);
}

export type OneWayAnovaTest = "ordinary" | "welch" | "brown_forsythe";

export interface OneWayAnovaParams {
  test: OneWayAnovaTest;
  alpha: number;
}

export interface OneWayAnovaGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface OneWayAnovaGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface OneWayAnovaOmnibus {
  available: boolean;
  method: OneWayAnovaTest;
  statistic: number | null;
  df1: number | null;
  df2: number | null;
  p_value: number | null;
  ss_between: number | null;
  ss_within: number | null;
  ss_total: number | null;
  ms_between: number | null;
  ms_within: number | null;
  eta_squared: number | null;
  omega_squared: number | null;
  note: string | null;
}

export interface OneWayAnovaHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface OneWayAnovaResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: OneWayAnovaParams;
  groups: OneWayAnovaGroupOption[];
  group_summaries: OneWayAnovaGroupSummary[];
  omnibus: OneWayAnovaOmnibus;
  homogeneity: OneWayAnovaHomogeneity;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeOneWayAnova(
  tableId: number | string,
  params: OneWayAnovaParams,
): Promise<OneWayAnovaResult> {
  return runAnalysisJob<OneWayAnovaResult>(tableId, "one-way-anova", params);
}

export interface KruskalWallisParams {
  alpha: number;
}

export interface KruskalWallisGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface KruskalWallisGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
  rank_sum: number | null;
  mean_rank: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface KruskalWallisOmnibus {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  total_n: number;
  num_groups: number;
  ties_present: boolean;
  tie_correction: number | null;
  epsilon_squared: number | null;
  note: string | null;
}

export interface KruskalWallisResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: KruskalWallisParams;
  groups: KruskalWallisGroupOption[];
  group_summaries: KruskalWallisGroupSummary[];
  omnibus: KruskalWallisOmnibus;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeKruskalWallis(
  tableId: number | string,
  params: KruskalWallisParams,
): Promise<KruskalWallisResult> {
  return runAnalysisJob<KruskalWallisResult>(tableId, "kruskal-wallis", params);
}

export interface FriedmanParams {
  alpha: number;
}

export interface FriedmanGroupOption {
  group_index: number;
  title: string;
  column_index: number;
}

export interface FriedmanBlocks {
  total_rows: number;
  blocks_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
}

export interface FriedmanBlockSummary {
  row_index: number;
  ranks: number[];
  tied: boolean;
}

export interface FriedmanGroupSummary {
  group_index: number;
  title: string;
  column_index: number;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
  rank_sum: number | null;
  mean_rank: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface FriedmanOmnibus {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  total_blocks: number;
  num_groups: number;
  ties_present: boolean;
  tie_correction: number | null;
  kendall_w: number | null;
  note: string | null;
}

export interface FriedmanResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: FriedmanParams;
  groups: FriedmanGroupOption[];
  blocks: FriedmanBlocks;
  block_summaries: FriedmanBlockSummary[];
  group_summaries: FriedmanGroupSummary[];
  omnibus: FriedmanOmnibus;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeFriedman(
  tableId: number | string,
  params: FriedmanParams,
): Promise<FriedmanResult> {
  return runAnalysisJob<FriedmanResult>(tableId, "friedman", params);
}

export interface RepeatedMeasuresAnovaParams {
  alpha: number;
}

export interface RepeatedMeasuresAnovaGroupOption {
  group_index: number;
  title: string;
  column_index: number;
}

export interface RepeatedMeasuresAnovaRows {
  total_rows: number;
  subjects_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
}

export interface RepeatedMeasuresAnovaGroupSummary {
  group_index: number;
  title: string;
  column_index: number;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  q1: number | null;
  q3: number | null;
  iqr: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface RepeatedMeasuresAnovaEffect {
  source: string;
  ss: number | null;
  df: number | null;
  ms: number | null;
  statistic: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
}

export interface RepeatedMeasuresAnovaSphericity {
  available: boolean;
  mauchly_available: boolean;
  mauchly_w: number | null;
  mauchly_df: number | null;
  mauchly_p_value: number | null;
  greenhouse_geisser_epsilon: number | null;
  greenhouse_geisser_df1: number | null;
  greenhouse_geisser_df2: number | null;
  greenhouse_geisser_p_value: number | null;
  huynh_feldt_epsilon: number | null;
  huynh_feldt_df1: number | null;
  huynh_feldt_df2: number | null;
  huynh_feldt_p_value: number | null;
  note: string | null;
}

export interface RepeatedMeasuresAnovaOmnibus {
  available: boolean;
  statistic: number | null;
  df1: number | null;
  df2: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
  subjects: number;
  num_groups: number;
  note: string | null;
}

export interface RepeatedMeasuresAnovaResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RepeatedMeasuresAnovaParams;
  groups: RepeatedMeasuresAnovaGroupOption[];
  rows: RepeatedMeasuresAnovaRows;
  group_summaries: RepeatedMeasuresAnovaGroupSummary[];
  effects: RepeatedMeasuresAnovaEffect[];
  residual_normality: NormalityTest;
  sphericity: RepeatedMeasuresAnovaSphericity;
  omnibus: RepeatedMeasuresAnovaOmnibus;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRepeatedMeasuresAnova(
  tableId: number | string,
  params: RepeatedMeasuresAnovaParams,
): Promise<RepeatedMeasuresAnovaResult> {
  return runAnalysisJob<RepeatedMeasuresAnovaResult>(tableId, "repeated-measures-anova", params);
}

export type RepeatedMeasuresPosthocAdjustment =
  | "benjamini_hochberg"
  | "benjamini_krieger_yekutieli"
  | "bonferroni"
  | "holm";

export interface RepeatedMeasuresPosthocParams {
  alternative: Alternative;
  confidence_level: number;
  alpha: number;
  adjustment: RepeatedMeasuresPosthocAdjustment;
}

export interface RepeatedMeasuresPosthocGroupOption {
  group_index: number;
  title: string;
  column_index: number;
}

export interface RepeatedMeasuresPosthocGroupSummary {
  group_index: number;
  title: string;
  column_index: number;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface RepeatedMeasuresPosthocComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  n_pairs: number;
  mean_difference: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  p_adjusted: number | null;
  raw_rejected: boolean | null;
  rejected: boolean | null;
  effect_size: number | null;
  note: string | null;
}

export interface RepeatedMeasuresPosthocAdjustmentResult {
  method: RepeatedMeasuresPosthocAdjustment;
  total_comparisons: number;
  family_size: number;
  raw_rejections: number;
  adjusted_rejections: number;
}

export interface RepeatedMeasuresPosthocResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RepeatedMeasuresPosthocParams;
  groups: RepeatedMeasuresPosthocGroupOption[];
  group_summaries: RepeatedMeasuresPosthocGroupSummary[];
  comparisons: RepeatedMeasuresPosthocComparison[];
  adjustment: RepeatedMeasuresPosthocAdjustmentResult;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRepeatedMeasuresPosthoc(
  tableId: number | string,
  params: RepeatedMeasuresPosthocParams,
): Promise<RepeatedMeasuresPosthocResult> {
  return runAnalysisJob<RepeatedMeasuresPosthocResult>(tableId, "repeated-measures-posthoc", params);
}

export interface RepeatedMeasuresMixedModelParams {
  alpha: number;
  adjustment: string;
}

export interface RepeatedMeasuresMixedModelGroupOption {
  group_index: number;
  title: string;
  column_index: number;
}

export interface RepeatedMeasuresMixedModelRows {
  total_rows: number;
  subjects: number;
  conditions: number;
  observations: number;
  missing_cells: number;
  non_numeric_cells: number;
}

export interface RepeatedMeasuresMixedModelResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RepeatedMeasuresMixedModelParams;
  groups: RepeatedMeasuresMixedModelGroupOption[];
  rows: RepeatedMeasuresMixedModelRows;
  likelihood_ratio: {
    available: boolean;
    statistic: number | null;
    df: number | null;
    p_value: number | null;
  };
  contrasts: {
    group_a: string;
    group_b: string;
    estimate: number | null;
    standard_error: number | null;
    df: number | null;
    statistic: number | null;
    p_value: number | null;
    p_adjusted: number | null;
    ci_lower: number | null;
    ci_upper: number | null;
    rejected: boolean | null;
  }[];
  residuals: {
    subject: number;
    condition: string;
    fitted: number | null;
    residual: number | null;
    standardized_residual: number | null;
    conditional_residual: number | null;
  }[];
  subject_random_effects: {
    subject: number;
    random_effect: number | null;
  }[];
  residual_normality: {
    available: boolean;
    statistic: number | null;
    p_value: number | null;
    note?: string | null;
  };
  residual_homogeneity: {
    available: boolean;
    statistic: number | null;
    df: number | null;
    p_value: number | null;
    note?: string | null;
  };
  missingness_by_subject: number[];
  missingness_by_condition: number[];
  missingness_patterns: {
    missing_conditions: string[];
    subjects: number;
  }[];
  influence: {
    subject: number;
    cook_distance: number | null;
    max_abs_residual: number | null;
    flagged: boolean;
  }[];
  residual_plot: FigurePayload | null;
  subject_variance: number | null;
  residual_variance: number | null;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRepeatedMeasuresMixedModel(
  tableId: number | string,
  params: RepeatedMeasuresMixedModelParams,
): Promise<RepeatedMeasuresMixedModelResult> {
  return runAnalysisJob<RepeatedMeasuresMixedModelResult>(tableId, "repeated-measures-mixed-model", params);
}

export interface RepeatedMeasuresTwoWayAnovaParams {
  alpha: number;
}

export interface RepeatedMeasuresTwoWayAnovaGroupOption {
  factor_a_index: number;
  title: string;
  column_indices: number[];
}

export interface RepeatedMeasuresTwoWayAnovaRowsGroup {
  factor_a_index: number;
  title: string;
  total_rows: number;
  subjects_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
}

export interface RepeatedMeasuresTwoWayAnovaRows {
  total_rows: number;
  subjects_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
  groups: RepeatedMeasuresTwoWayAnovaRowsGroup[];
}

export interface RepeatedMeasuresTwoWayAnovaCellSummary {
  factor_a_index: number;
  factor_a_level: string;
  factor_b_index: number;
  factor_b_level: string;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  notes: string[];
}

export interface RepeatedMeasuresTwoWayAnovaEffect {
  source: string;
  stratum: string;
  ss: number | null;
  df: number | null;
  ms: number | null;
  statistic: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
  note: string | null;
}

export interface RepeatedMeasuresTwoWayAnovaSphericityCorrection {
  epsilon: number | null;
  df2: number | null;
  factor_b_df1: number | null;
  factor_b_p_value: number | null;
  interaction_df1: number | null;
  interaction_p_value: number | null;
}

export interface RepeatedMeasuresTwoWayAnovaSphericity {
  available: boolean;
  mauchly_available: boolean;
  mauchly_w: number | null;
  mauchly_df: number | null;
  mauchly_p_value: number | null;
  greenhouse_geisser: RepeatedMeasuresTwoWayAnovaSphericityCorrection;
  huynh_feldt: RepeatedMeasuresTwoWayAnovaSphericityCorrection;
  note: string | null;
}

export interface RepeatedMeasuresTwoWayAnovaResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RepeatedMeasuresTwoWayAnovaParams;
  factor_a_levels: string[];
  factor_b_levels: string[];
  groups: RepeatedMeasuresTwoWayAnovaGroupOption[];
  rows: RepeatedMeasuresTwoWayAnovaRows;
  factor_a_means: (number | null)[];
  factor_b_means: (number | null)[];
  cell_summaries: RepeatedMeasuresTwoWayAnovaCellSummary[];
  effects: RepeatedMeasuresTwoWayAnovaEffect[];
  residual_normality: NormalityTest;
  sphericity: RepeatedMeasuresTwoWayAnovaSphericity;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRepeatedMeasuresTwoWayAnova(
  tableId: number | string,
  params: RepeatedMeasuresTwoWayAnovaParams,
): Promise<RepeatedMeasuresTwoWayAnovaResult> {
  return runAnalysisJob<RepeatedMeasuresTwoWayAnovaResult>(tableId, "repeated-measures-two-way-anova", params);
}

export type SimpleEffectAdjustment =
  | "holm"
  | "bonferroni"
  | "benjamini_hochberg"
  | "benjamini_krieger_yekutieli"
  | "none";

export type SimpleEffectErrorTerm = "separate" | "pooled";

export interface RepeatedMeasuresSimpleEffectsParams {
  adjustment: SimpleEffectAdjustment;
  error_term: SimpleEffectErrorTerm;
  alpha: number;
  confidence_level: number;
}

export interface RepeatedMeasuresSimpleEffectsGroupOption {
  factor_a_index: number;
  title: string;
  column_indices: number[];
}

export interface RepeatedMeasuresSimpleEffectsRowsGroup {
  factor_a_index: number;
  title: string;
  total_rows: number;
  subjects_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
}

export interface RepeatedMeasuresSimpleEffectsRows {
  total_rows: number;
  subjects_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
  groups: RepeatedMeasuresSimpleEffectsRowsGroup[];
}

export interface SimpleEffectWithin {
  factor_a_index: number;
  factor_a_level: string;
  available: boolean;
  n: number;
  ss_between: number | null;
  ss_error: number | null;
  df1: number | null;
  df2: number | null;
  statistic: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
  note: string | null;
}

export interface SimpleEffectBetween {
  factor_b_index: number;
  factor_b_level: string;
  available: boolean;
  n_total: number;
  ss_between: number | null;
  ss_error: number | null;
  df1: number | null;
  df2: number | null;
  statistic: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
  note: string | null;
}

export interface WithinComparison {
  factor_a_index: number;
  factor_a_level: string;
  factor_b_a_index: number;
  factor_b_b_index: number;
  factor_b_a_level: string;
  factor_b_b_level: string;
  available: boolean;
  n_pairs: number;
  mean_difference: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  p_adjusted: number | null;
  rejected: boolean | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface BetweenComparison {
  factor_b_index: number;
  factor_b_level: string;
  factor_a_a_index: number;
  factor_a_b_index: number;
  factor_a_a_level: string;
  factor_a_b_level: string;
  available: boolean;
  n_a: number;
  n_b: number;
  mean_difference: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  p_adjusted: number | null;
  rejected: boolean | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface RepeatedMeasuresSimpleEffectsResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RepeatedMeasuresSimpleEffectsParams;
  factor_a_levels: string[];
  factor_b_levels: string[];
  groups: RepeatedMeasuresSimpleEffectsGroupOption[];
  rows: RepeatedMeasuresSimpleEffectsRows;
  simple_effects_b: SimpleEffectWithin[];
  simple_effects_a: SimpleEffectBetween[];
  within_comparisons: WithinComparison[];
  between_comparisons: BetweenComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRepeatedMeasuresSimpleEffects(
  tableId: number | string,
  params: RepeatedMeasuresSimpleEffectsParams,
): Promise<RepeatedMeasuresSimpleEffectsResult> {
  return runAnalysisJob<RepeatedMeasuresSimpleEffectsResult>(tableId, "repeated-measures-simple-effects", params);
}

export interface NemenyiParams {
  alpha: number;
  confidence_level: number;
}

export interface NemenyiGroupOption {
  group_index: number;
  title: string;
  column_index: number;
}

export interface NemenyiBlocks {
  total_rows: number;
  blocks_used: number;
  excluded_rows: number;
  excluded_missing_cells: number;
  excluded_non_numeric_cells: number;
}

export interface NemenyiGroupSummary {
  group_index: number;
  title: string;
  column_index: number;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  rank_sum: number | null;
  mean_rank: number | null;
  notes: string[];
}

export interface NemenyiComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  q_statistic: number | null;
  p_value: number | null;
  mean_rank_difference: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  rejected: boolean | null;
  note: string | null;
}

export interface NemenyiResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NemenyiParams;
  groups: NemenyiGroupOption[];
  blocks: NemenyiBlocks;
  group_summaries: NemenyiGroupSummary[];
  comparisons: NemenyiComparison[];
  num_groups: number;
  total_n: number;
  ties_present: boolean;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNemenyi(
  tableId: number | string,
  params: NemenyiParams,
): Promise<NemenyiResult> {
  return runAnalysisJob<NemenyiResult>(tableId, "nemenyi", params);
}

export interface TwoWayAnovaParams {
  alpha: number;
}

export interface TwoWayAnovaEffect {
  source: string;
  ss: number | null;
  df: number | null;
  ms: number | null;
  statistic: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
}

export interface TwoWayAnovaCellSummary {
  factor_a_index: number;
  factor_a_level: string;
  factor_b_index: number;
  factor_b_level: string;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  notes: string[];
}

export interface TwoWayAnovaResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: TwoWayAnovaParams;
  factor_a_levels: string[];
  factor_b_levels: string[];
  cell_summaries: TwoWayAnovaCellSummary[];
  factor_a_means: (number | null)[];
  factor_b_means: (number | null)[];
  effects: TwoWayAnovaEffect[];
  residual_normality: NormalityTest;
  homogeneity: OneWayAnovaHomogeneity;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeTwoWayAnova(
  tableId: number | string,
  params: TwoWayAnovaParams,
): Promise<TwoWayAnovaResult> {
  return runAnalysisJob<TwoWayAnovaResult>(tableId, "two-way-anova", params);
}

export interface NewmanKeulsParams {
  alpha: number;
  confidence_level: number;
}

export interface NewmanKeulsGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface NewmanKeulsGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface NewmanKeulsAnova {
  available: boolean;
  mse: number | null;
  df: number | null;
  q_critical: number | null;
  total_n: number;
  num_groups: number;
  note: string | null;
}

export interface NewmanKeulsHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface NewmanKeulsComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  q_statistic: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface NewmanKeulsResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NewmanKeulsParams;
  groups: NewmanKeulsGroupOption[];
  group_summaries: NewmanKeulsGroupSummary[];
  anova: NewmanKeulsAnova;
  homogeneity: NewmanKeulsHomogeneity;
  comparisons: NewmanKeulsComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNewmanKeuls(
  tableId: number | string,
  params: NewmanKeulsParams,
): Promise<NewmanKeulsResult> {
  return runAnalysisJob<NewmanKeulsResult>(tableId, "newman-keuls", params);
}

export interface TrendTestParams {
  alpha: number;
  confidence_level: number;
}

export interface TrendTestGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface TrendTestGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface TrendTestAnova {
  available: boolean;
  mse: number | null;
  df: number | null;
  total_n: number;
  num_groups: number;
  note: string | null;
}

export interface TrendTestHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface TrendTestTrend {
  available: boolean;
  slope: number | null;
  standard_error: number | null;
  t_statistic: number | null;
  df: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  r_squared: number | null;
  ss_linear: number | null;
  note: string | null;
}

export interface TrendTestLinearity {
  available: boolean;
  ss: number | null;
  df: number | null;
  f_statistic: number | null;
  p_value: number | null;
  rejected: boolean | null;
  note: string | null;
}

export interface TrendTestResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: TrendTestParams;
  groups: TrendTestGroupOption[];
  group_summaries: TrendTestGroupSummary[];
  anova: TrendTestAnova;
  homogeneity: TrendTestHomogeneity;
  trend: TrendTestTrend;
  linearity: TrendTestLinearity;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeTrendTest(
  tableId: number | string,
  params: TrendTestParams,
): Promise<TrendTestResult> {
  return runAnalysisJob<TrendTestResult>(tableId, "trend-test", params);
}

export interface TukeyHsdParams {
  alpha: number;
  confidence_level: number;
}

export interface TukeyHsdGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface TukeyHsdGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface TukeyHsdAnova {
  available: boolean;
  mse: number | null;
  df: number | null;
  q_critical: number | null;
  total_n: number;
  num_groups: number;
  note: string | null;
}

export interface TukeyHsdHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface TukeyHsdComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  q_statistic: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface TukeyHsdResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: TukeyHsdParams;
  groups: TukeyHsdGroupOption[];
  group_summaries: TukeyHsdGroupSummary[];
  anova: TukeyHsdAnova;
  homogeneity: TukeyHsdHomogeneity;
  comparisons: TukeyHsdComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeTukeyHsd(
  tableId: number | string,
  params: TukeyHsdParams,
): Promise<TukeyHsdResult> {
  return runAnalysisJob<TukeyHsdResult>(tableId, "tukey-hsd", params);
}

export interface GamesHowellParams {
  alpha: number;
  confidence_level: number;
}

export interface GamesHowellGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface GamesHowellGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  variance: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface GamesHowellHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface GamesHowellComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  df: number | null;
  q_statistic: number | null;
  q_critical: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface GamesHowellResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: GamesHowellParams;
  groups: GamesHowellGroupOption[];
  group_summaries: GamesHowellGroupSummary[];
  homogeneity: GamesHowellHomogeneity;
  comparisons: GamesHowellComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeGamesHowell(
  tableId: number | string,
  params: GamesHowellParams,
): Promise<GamesHowellResult> {
  return runAnalysisJob<GamesHowellResult>(tableId, "games-howell", params);
}

export interface TamhaneT2Params {
  alpha: number;
  confidence_level: number;
}

export interface TamhaneT2GroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface TamhaneT2GroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  variance: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface TamhaneT2Homogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface TamhaneT2Comparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  df: number | null;
  t_statistic: number | null;
  t_critical: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface TamhaneT2Result {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: TamhaneT2Params;
  groups: TamhaneT2GroupOption[];
  group_summaries: TamhaneT2GroupSummary[];
  homogeneity: TamhaneT2Homogeneity;
  comparisons: TamhaneT2Comparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeTamhaneT2(
  tableId: number | string,
  params: TamhaneT2Params,
): Promise<TamhaneT2Result> {
  return runAnalysisJob<TamhaneT2Result>(tableId, "tamhane-t2", params);
}

export interface HolmSidakParams {
  alpha: number;
  confidence_level: number;
}

export interface HolmSidakGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface HolmSidakGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  variance: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface HolmSidakHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface HolmSidakComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  df: number | null;
  t_statistic: number | null;
  t_critical: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface HolmSidakResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: HolmSidakParams;
  groups: HolmSidakGroupOption[];
  group_summaries: HolmSidakGroupSummary[];
  homogeneity: HolmSidakHomogeneity;
  comparisons: HolmSidakComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeHolmSidak(
  tableId: number | string,
  params: HolmSidakParams,
): Promise<HolmSidakResult> {
  return runAnalysisJob<HolmSidakResult>(tableId, "holm-sidak", params);
}

export interface FisherLSDParams {
  alpha: number;
  confidence_level: number;
}

export interface FisherLSDGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface FisherLSDGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  variance: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface FisherLSDHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface FisherLSDComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  df: number | null;
  t_statistic: number | null;
  t_critical: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface FisherLSDResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: FisherLSDParams;
  groups: FisherLSDGroupOption[];
  group_summaries: FisherLSDGroupSummary[];
  homogeneity: FisherLSDHomogeneity;
  comparisons: FisherLSDComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeFisherLSD(
  tableId: number | string,
  params: FisherLSDParams,
): Promise<FisherLSDResult> {
  return runAnalysisJob<FisherLSDResult>(tableId, "fisher-lsd", params);
}

export interface DunnettT3Params {
  alpha: number;
  confidence_level: number;
}

export interface DunnettT3GroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface DunnettT3GroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  variance: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface DunnettT3Homogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface DunnettT3Comparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  df: number | null;
  t_statistic: number | null;
  t_critical: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface DunnettT3Result {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: DunnettT3Params;
  groups: DunnettT3GroupOption[];
  group_summaries: DunnettT3GroupSummary[];
  homogeneity: DunnettT3Homogeneity;
  comparisons: DunnettT3Comparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeDunnettT3(
  tableId: number | string,
  params: DunnettT3Params,
): Promise<DunnettT3Result> {
  return runAnalysisJob<DunnettT3Result>(tableId, "dunnett-t3", params);
}

export interface DunnettParams {
  alpha: number;
  confidence_level: number;
  control_group_index: number;
}

export interface DunnettGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface DunnettGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface DunnettAnova {
  available: boolean;
  mse: number | null;
  df: number | null;
  d_critical: number | null;
  total_n: number;
  num_groups: number;
  note: string | null;
}

export interface DunnettHomogeneity {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface DunnettComparison {
  comparison_index: number;
  group_index: number;
  group_title: string;
  control_group_index: number;
  control_group_title: string;
  available: boolean;
  mean_difference: number | null;
  standard_error: number | null;
  t_statistic: number | null;
  p_value: number | null;
  rejected: boolean | null;
  ci_lower: number | null;
  ci_upper: number | null;
  effect_size: number | null;
  effect_size_ci_lower: number | null;
  effect_size_ci_upper: number | null;
  note: string | null;
}

export interface DunnettResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: DunnettParams;
  groups: DunnettGroupOption[];
  group_summaries: DunnettGroupSummary[];
  anova: DunnettAnova;
  homogeneity: DunnettHomogeneity;
  comparisons: DunnettComparison[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeDunnett(
  tableId: number | string,
  params: DunnettParams,
): Promise<DunnettResult> {
  return runAnalysisJob<DunnettResult>(tableId, "dunnett", params);
}

export type DunnPosthocAdjustment =
  | "benjamini_hochberg"
  | "benjamini_krieger_yekutieli"
  | "bonferroni"
  | "holm";

export interface DunnPosthocParams {
  alpha: number;
  confidence_level: number;
  adjustment: DunnPosthocAdjustment;
}

export interface DunnPosthocGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface DunnPosthocGroupSummary {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  rank_sum: number | null;
  mean_rank: number | null;
  notes: string[];
}

export interface DunnPosthocComparison {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  z_value: number | null;
  p_value: number | null;
  adjusted_p_value: number | null;
  mean_rank_difference: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  raw_rejected: boolean | null;
  rejected: boolean | null;
  note: string | null;
}

export interface DunnPosthocAdjustmentResult {
  method: DunnPosthocAdjustment;
  total_comparisons: number;
  family_size: number;
  raw_rejections: number;
  adjusted_rejections: number;
}

export interface DunnPosthocResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: DunnPosthocParams;
  groups: DunnPosthocGroupOption[];
  group_summaries: DunnPosthocGroupSummary[];
  comparisons: DunnPosthocComparison[];
  adjustment: DunnPosthocAdjustmentResult;
  total_n: number;
  num_groups: number;
  ties_present: boolean;
  tie_correction: number | null;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeDunnPosthoc(
  tableId: number | string,
  params: DunnPosthocParams,
): Promise<DunnPosthocResult> {
  return runAnalysisJob<DunnPosthocResult>(tableId, "dunn-posthoc", params);
}

export interface RoutParams {
  q: number;
}

export interface RoutPoint {
  row_index: number;
  value: number;
  residual: number | null;
  tested: boolean;
  t_ratio: number | null;
  p_value: number | null;
  threshold: number | null;
  is_outlier: boolean;
}

export interface RoutColumnResult {
  column_index: number;
  title: string;
  n: number;
  missing: number;
  non_numeric: number;
  available: boolean;
  q: number;
  robust_center: number | null;
  rsdr: number | null;
  df: number | null;
  points: RoutPoint[];
  outlier_count: number;
  trimmed_n: number;
  trimmed_mean: number | null;
  trimmed_sd: number | null;
  trimmed_sem: number | null;
  note: string | null;
  notes: string[];
}

export interface RoutResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RoutParams;
  columns: RoutColumnResult[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeRout(
  tableId: number | string,
  params: RoutParams,
): Promise<RoutResult> {
  return runAnalysisJob<RoutResult>(tableId, "rout", params);
}

export type ColumnGraphType =
  | "dot"
  | "bar"
  | "box"
  | "violin"
  | "qq"
  | "histogram"
  | "effect-size"
  | "rank-interval";
export type BarStatistic = "mean" | "median";
export type ErrorBarType = "none" | "sd" | "sem" | "ci";
export type GraphPointShape =
  | "circle"
  | "square"
  | "diamond"
  | "triangle-up"
  | "cross";

export interface GraphStyle {
  color: string;
  background_color: string;
  font_family: string;
  font_size: number;
  title: string;
  x_axis_title: string;
  y_axis_title: string;
  point_shape: GraphPointShape;
  point_size: number;
}

export interface SignificanceBracket {
  group_a_index: number;
  group_b_index: number;
  label: string;
  p_value: number | null;
}

export type PosthocAnalysis =
  | "tukey-hsd"
  | "games-howell"
  | "tamhane-t2"
  | "fisher-lsd"
  | "holm-sidak"
  | "dunnett-t3"
  | "newman-keuls"
  | "dunnett"
  | "dunn-posthoc"
  | "nemenyi";

export interface PosthocBracketSource {
  analysis: PosthocAnalysis;
  only_significant: boolean;
  params: {
    alpha: number;
    confidence_level?: number;
    control_group_index?: number;
    adjustment?: string;
  };
}

export interface ColumnGraphParams {
  graph_type: ColumnGraphType;
  bar_statistic: BarStatistic;
  error_bar: ErrorBarType;
  confidence_level: number;
  frequency_bins: number;
  show_labels: boolean;
  significance_brackets: SignificanceBracket[];
  bracket_source: PosthocBracketSource | null;
  style: GraphStyle;
}

export interface FigurePayload {
  data: Data[];
  layout: Partial<Layout>;
}

export interface GraphColumnResult {
  column_index: number;
  title: string;
  n: number;
  missing: number;
  non_numeric: number;
  available: boolean;
  note: string | null;
  notes: string[];
}

export interface ColumnGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: ColumnGraphParams;
  figure: FigurePayload;
  columns: GraphColumnResult[];
  brackets: SignificanceBracket[];
  notes: string[];
}

export function computeColumnGraph(
  tableId: number | string,
  params: ColumnGraphParams,
): Promise<ColumnGraphResult> {
  return apiFetch<ColumnGraphResult>(`/api/tables/${tableId}/graphs/column`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export type NonlinearEquation =
  | "linear"
  | "exponential_growth"
  | "one_phase_decay"
  | "michaelis_menten"
  | "four_parameter_logistic"
  | "gaussian"
  | "two_phase_decay"
  | "three_parameter_logistic"
  | "logistic_growth"
  | "gompertz"
  | "hill"
  | "one_site_binding"
  | "power"
  | "logarithmic"
  | "quadratic"
  | "exponential_decay"
  | "weibull"
  | "inhibitor_dose_response"
  | "inverse_x"
  | "sine_wave"
  | "custom";

export type XyGraphType = "scatter" | "line" | "regression" | "nonlinear";

export interface XySeriesStyle {
  color: string;
  point_shape: GraphPointShape;
}

export interface XyGraphStyle extends GraphStyle {
  line_width: number;
  series_styles: XySeriesStyle[];
}

export interface NonlinearParameterBounds {
  lower?: number | null;
  upper?: number | null;
}

export type NonlinearWeightBy =
  | "none"
  | "inverse_y"
  | "inverse_y_squared"
  | "inverse_x_squared";

export interface XyGraphParams {
  graph_type: XyGraphType;
  confidence_level: number;
  equation?: NonlinearEquation | null;
  custom_equation?: CustomEquation | null;
  initial_values?: Record<string, number> | null;
  fixed_values?: Record<string, number> | null;
  bounds?: Record<string, NonlinearParameterBounds> | null;
  shared_parameters?: string[] | null;
  interpolation_y?: number[] | null;
  weight_by?: NonlinearWeightBy;
  refit_omitted_indices?: number[];
  style: XyGraphStyle;
}

export interface GraphSeriesResult {
  column_index: number;
  title: string;
  n: number;
  missing: number;
  non_numeric: number;
  available: boolean;
  note: string | null;
  notes: string[];
}

export interface XyRefitStats {
  slope: number | null;
  intercept: number | null;
  r_squared: number | null;
  point_count: number;
}

export interface XyRefitComparison {
  omitted_indices: number[];
  original: XyRefitStats;
  refit: XyRefitStats;
}

export interface XyGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: XyGraphParams;
  x_column_index: number;
  x_column_title: string;
  figure: FigurePayload;
  series: GraphSeriesResult[];
  refit_flagged_indices: number[];
  refit_comparisons: XyRefitComparison[];
  notes: string[];
}

export function computeXyGraph(
  tableId: number | string,
  params: XyGraphParams,
): Promise<XyGraphResult> {
  return apiFetch<XyGraphResult>(`/api/tables/${tableId}/graphs/xy`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export type GroupedGraphType = "bar" | "effect-size" | "rank-interval";

export interface GroupedGraphParams {
  graph_type: GroupedGraphType;
  bar_statistic: BarStatistic;
  error_bar: ErrorBarType;
  confidence_level: number;
  show_labels: boolean;
  significance_brackets: SignificanceBracket[];
  bracket_source: PosthocBracketSource | null;
  style: GraphStyle;
}

export interface GraphGroupResult {
  group_index: number;
  title: string;
  column_indices: number[];
  n: number;
  missing: number;
  non_numeric: number;
  available: boolean;
  note: string | null;
  notes: string[];
}

export interface GroupedGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: GroupedGraphParams;
  figure: FigurePayload;
  groups: GraphGroupResult[];
  brackets: SignificanceBracket[];
  notes: string[];
}

export function computeGroupedGraph(
  tableId: number | string,
  params: GroupedGraphParams,
): Promise<GroupedGraphResult> {
  return apiFetch<GroupedGraphResult>(`/api/tables/${tableId}/graphs/grouped`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}


export type VolcanoEffectMetric = "mean_difference" | "cohens_d";
export type VolcanoPValueType = "raw" | "adjusted";
export type VolcanoDirection = "up" | "down" | "none";

export interface VolcanoGraphStyle extends GraphStyle {
  down_color: string;
  non_significant_color: string;
}

export interface VolcanoGraphParams {
  analysis: MultipleTParams;
  effect_metric: VolcanoEffectMetric;
  p_value_type: VolcanoPValueType;
  alpha: number;
  effect_threshold: number;
  show_labels: boolean;
  style: VolcanoGraphStyle;
}

export interface VolcanoPointResult {
  comparison_index: number;
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  available: boolean;
  effect: number | null;
  p_value: number | null;
  neg_log10_p: number | null;
  significant: boolean | null;
  direction: VolcanoDirection | null;
  note: string | null;
}

export interface VolcanoGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: VolcanoGraphParams;
  groups: MultipleTGroupOption[];
  figure: FigurePayload;
  points: VolcanoPointResult[];
  notes: string[];
}

export function computeVolcanoGraph(
  tableId: number | string,
  params: VolcanoGraphParams,
): Promise<VolcanoGraphResult> {
  return apiFetch<VolcanoGraphResult>(`/api/tables/${tableId}/graphs/volcano`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface ContingencyGraphStyle extends GraphStyle {
  series_colors: string[];
}

export type ContingencyGraphType = "grouped" | "stacked" | "percent";
export type ContingencyGraphOrientation = "vertical" | "horizontal";
export type ContingencyPercentBase = "row" | "column";

export interface ContingencyGraphParams {
  graph_type: ContingencyGraphType;
  orientation: ContingencyGraphOrientation;
  percent_base: ContingencyPercentBase;
  show_labels: boolean;
  show_expected_residuals: boolean;
  show_chi_square: boolean;
  chi_square_yates_correction: boolean;
  show_fisher_exact: boolean;
  style: ContingencyGraphStyle;
}

export interface ContingencyGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: ContingencyGraphParams;
  figure: FigurePayload;
  row_labels: string[];
  column_labels: string[];
  counts: number[][];
  notes: string[];
}

export interface ContingencyGraphSettingsResult {
  table_id: number;
  params: ContingencyGraphParams;
  saved: boolean;
}

export function computeContingencyGraph(
  tableId: number | string,
  params: ContingencyGraphParams,
): Promise<ContingencyGraphResult> {
  return apiFetch<ContingencyGraphResult>(
    `/api/tables/${tableId}/graphs/contingency`,
    {
      method: "POST",
      body: JSON.stringify(params),
    },
  );
}

export interface SurvivalGraphStyle extends GraphStyle {
  line_width: number;
  censor_tick_size: number;
  series_colors: string[];
}

export interface SurvivalGraphParams {
  show_confidence_bands: boolean;
  show_at_risk_table: boolean;
  show_median_annotations: boolean;
  show_log_rank_annotation: boolean;
  style: SurvivalGraphStyle;
}

export interface SurvivalGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: SurvivalGraphParams;
  figure: FigurePayload;
  groups: string[];
  notes: string[];
}

export interface SurvivalGraphSettingsResult {
  table_id: number;
  params: SurvivalGraphParams;
  saved: boolean;
}

export function computeSurvivalGraph(
  tableId: number | string,
  params: SurvivalGraphParams,
): Promise<SurvivalGraphResult> {
  return apiFetch<SurvivalGraphResult>(
    `/api/tables/${tableId}/graphs/survival`,
    {
      method: "POST",
      body: JSON.stringify(params),
    },
  );
}

export type PieGraphType = "pie" | "donut";

export interface PieGraphStyle extends GraphStyle {
  series_colors: string[];
}

export interface PieGraphParams {
  graph_type: PieGraphType;
  hole: number;
  show_labels: boolean;
  show_legend: boolean;
  style: PieGraphStyle;
}

export interface PieGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: PieGraphParams;
  figure: FigurePayload;
  labels: string[];
  values: number[];
  notes: string[];
}

export interface PieGraphSettingsResult {
  table_id: number;
  params: PieGraphParams;
  saved: boolean;
}

export function computePieGraph(
  tableId: number | string,
  params: PieGraphParams,
): Promise<PieGraphResult> {
  return apiFetch<PieGraphResult>(`/api/tables/${tableId}/graphs/pie`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface RocGraphStyle extends GraphStyle {
  line_width: number;
}

export interface RocGraphParams {
  analysis: RocParams;
  show_diagonal: boolean;
  show_auc_annotation: boolean;
  style: RocGraphStyle;
}

export interface RocGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: RocGraphParams;
  figure: FigurePayload;
  groups: RocGroup[];
  auc: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  notes: string[];
}

export interface RocGraphSettingsResult {
  table_id: number;
  params: RocGraphParams;
  saved: boolean;
}

export function computeRocGraph(
  tableId: number | string,
  params: RocGraphParams,
): Promise<RocGraphResult> {
  return apiFetch<RocGraphResult>(`/api/tables/${tableId}/graphs/roc`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface AucGraphStyle extends GraphStyle {
  line_width: number;
  fill_color: string;
}

export interface AucGraphParams {
  analysis: AreaUnderCurveParams;
  show_baseline: boolean;
  show_range: boolean;
  show_auc_annotation: boolean;
  style: AucGraphStyle;
}

export interface AucGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: AucGraphParams;
  figure: FigurePayload;
  auc: number | null;
  auc_ci_lower: number | null;
  auc_ci_upper: number | null;
  notes: string[];
}

export interface AucGraphSettingsResult {
  table_id: number;
  params: AucGraphParams;
  saved: boolean;
}

export function computeAucGraph(
  tableId: number | string,
  params: AucGraphParams,
): Promise<AucGraphResult> {
  return apiFetch<AucGraphResult>(`/api/tables/${tableId}/graphs/auc`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function getAucGraphSettings(
  tableId: number | string,
): Promise<AucGraphSettingsResult> {
  return apiFetch<AucGraphSettingsResult>(`/api/tables/${tableId}/graphs/auc/settings`);
}

export function saveAucGraphSettings(
  tableId: number | string,
  params: AucGraphParams,
): Promise<AucGraphSettingsResult> {
  return apiFetch<AucGraphSettingsResult>(`/api/tables/${tableId}/graphs/auc/settings`, {
    method: "PUT",
    body: JSON.stringify(params),
  });
}

export function clearAucGraphSettings(
  tableId: number | string,
): Promise<AucGraphSettingsResult> {
  return apiFetch<AucGraphSettingsResult>(`/api/tables/${tableId}/graphs/auc/settings`, {
    method: "DELETE",
  });
}

export function exportAucGraph(
  tableId: number | string,
  graph: AucGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/auc/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export interface BlandAltmanGraphStyle extends GraphStyle {
  line_width: number;
}

export interface BlandAltmanGraphParams {
  analysis: BlandAltmanParams;
  show_bias_line: boolean;
  show_loa_lines: boolean;
  show_zero_line: boolean;
  show_annotations: boolean;
  show_proportional_bias_annotation: boolean;
  style: BlandAltmanGraphStyle;
}

export interface BlandAltmanGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: BlandAltmanGraphParams;
  figure: FigurePayload;
  bias: number | null;
  lower_loa: number | null;
  upper_loa: number | null;
  notes: string[];
}

export interface BlandAltmanGraphSettingsResult {
  table_id: number;
  params: BlandAltmanGraphParams;
  saved: boolean;
}

export function computeBlandAltmanGraph(
  tableId: number | string,
  params: BlandAltmanGraphParams,
): Promise<BlandAltmanGraphResult> {
  return apiFetch<BlandAltmanGraphResult>(
    `/api/tables/${tableId}/graphs/bland-altman`,
    {
      method: "POST",
      body: JSON.stringify(params),
    },
  );
}

export type GraphExportFormat = "png" | "svg" | "pdf";

export interface GraphExportParams {
  format: GraphExportFormat;
  width_inches: number;
  height_inches: number;
  dpi: number;
}

export interface GraphExportDefaultsResult {
  table_id: number;
  params: GraphExportParams;
  saved: boolean;
}

export interface GraphExportFile {
  blob: Blob;
  filename: string;
}

export type AnalysisTableValue = string | number | boolean | null;

export interface AnalysisTableExportRequest {
  filename_stem: string;
  columns: string[];
  rows: AnalysisTableValue[][];
}

function formatErrorDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => {
      if (item && typeof item === "object" && "msg" in item) {
        return String(item.msg);
      }
      return String(item);
    });
    return messages.length > 0 ? messages.join("; ") : null;
  }
  return null;
}

async function apiFetchFile(
  path: string,
  options: RequestInit,
  fallbackFilename: string,
): Promise<GraphExportFile> {
  const headers = new Headers(options.headers);
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, {
    ...options,
    headers,
    credentials: "same-origin",
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      const parsed = formatErrorDetail(body.detail);
      if (parsed) detail = parsed;
    } catch {
      // Keep the default message.
    }
    throw new ApiError(response.status, detail);
  }
  const disposition = response.headers.get("Content-Disposition");
  const match = disposition?.match(/filename="([^"]+)"/i);
  return {
    blob: await response.blob(),
    filename: match ? match[1] : fallbackFilename,
  };
}

export function exportColumnGraph(
  tableId: number | string,
  graph: ColumnGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/column/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportXyGraph(
  tableId: number | string,
  graph: XyGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/xy/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportGroupedGraph(
  tableId: number | string,
  graph: GroupedGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/grouped/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportVolcanoGraph(
  tableId: number | string,
  graph: VolcanoGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/volcano/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportContingencyGraph(
  tableId: number | string,
  graph: ContingencyGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/contingency/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportSurvivalGraph(
  tableId: number | string,
  graph: SurvivalGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/survival/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportPieGraph(
  tableId: number | string,
  graph: PieGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/pie/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportRocGraph(
  tableId: number | string,
  graph: RocGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/roc/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportBlandAltmanGraph(
  tableId: number | string,
  graph: BlandAltmanGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/bland-altman/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportAnalysisFigure(
  figure: FigurePayload,
  filenameStem: string,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    "/api/exports/figure",
    {
      method: "POST",
      body: JSON.stringify({
        figure,
        export: exportParams,
        filename_stem: filenameStem,
      }),
    },
    `analysis.${exportParams.format}`,
  );
}

export function exportAnalysisTable(
  request: AnalysisTableExportRequest,
): Promise<GraphExportFile> {
  return apiFetchFile(
    "/api/exports/table",
    {
      method: "POST",
      body: JSON.stringify(request),
    },
    "analysis.csv",
  );
}

export function getGraphExportDefaults(
  tableId: number | string,
  figure: "bubble" | "influence_plot" = "bubble",
): Promise<GraphExportDefaultsResult> {
  return apiFetch<GraphExportDefaultsResult>(
    `/api/tables/${tableId}/graphs/export-defaults?figure=${figure}`,
  );
}

export function saveGraphExportDefaults(
  tableId: number | string,
  params: GraphExportParams,
  figure: "bubble" | "influence_plot" = "bubble",
): Promise<GraphExportDefaultsResult> {
  return apiFetch<GraphExportDefaultsResult>(
    `/api/tables/${tableId}/graphs/export-defaults?figure=${figure}`,
    {
      method: "PUT",
      body: JSON.stringify(params),
    },
  );
}

export function clearGraphExportDefaults(
  tableId: number | string,
  figure: "bubble" | "influence_plot" = "bubble",
): Promise<GraphExportDefaultsResult> {
  return apiFetch<GraphExportDefaultsResult>(
    `/api/tables/${tableId}/graphs/export-defaults?figure=${figure}`,
    { method: "DELETE" },
  );
}

export interface ColumnGraphSettingsResult {
  table_id: number;
  params: ColumnGraphParams;
  saved: boolean;
}

export interface XyGraphSettingsResult {
  table_id: number;
  params: XyGraphParams;
  saved: boolean;
}

export interface GroupedGraphSettingsResult {
  table_id: number;
  params: GroupedGraphParams;
  saved: boolean;
}

export interface VolcanoGraphSettingsResult {
  table_id: number;
  params: VolcanoGraphParams;
  saved: boolean;
}

export function getColumnGraphSettings(
  tableId: number | string,
): Promise<ColumnGraphSettingsResult> {
  return apiFetch<ColumnGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/column/settings`,
  );
}

export function saveColumnGraphSettings(
  tableId: number | string,
  params: ColumnGraphParams,
): Promise<ColumnGraphSettingsResult> {
  return apiFetch<ColumnGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/column/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearColumnGraphSettings(
  tableId: number | string,
): Promise<ColumnGraphSettingsResult> {
  return apiFetch<ColumnGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/column/settings`,
    { method: "DELETE" },
  );
}

export function getXyGraphSettings(
  tableId: number | string,
): Promise<XyGraphSettingsResult> {
  return apiFetch<XyGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/xy/settings`,
  );
}

export function saveXyGraphSettings(
  tableId: number | string,
  params: XyGraphParams,
): Promise<XyGraphSettingsResult> {
  return apiFetch<XyGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/xy/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearXyGraphSettings(
  tableId: number | string,
): Promise<XyGraphSettingsResult> {
  return apiFetch<XyGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/xy/settings`,
    { method: "DELETE" },
  );
}

export function getGroupedGraphSettings(
  tableId: number | string,
): Promise<GroupedGraphSettingsResult> {
  return apiFetch<GroupedGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/grouped/settings`,
  );
}

export function saveGroupedGraphSettings(
  tableId: number | string,
  params: GroupedGraphParams,
): Promise<GroupedGraphSettingsResult> {
  return apiFetch<GroupedGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/grouped/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearGroupedGraphSettings(
  tableId: number | string,
): Promise<GroupedGraphSettingsResult> {
  return apiFetch<GroupedGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/grouped/settings`,
    { method: "DELETE" },
  );
}

export function getVolcanoGraphSettings(
  tableId: number | string,
): Promise<VolcanoGraphSettingsResult> {
  return apiFetch<VolcanoGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/volcano/settings`,
  );
}

export function saveVolcanoGraphSettings(
  tableId: number | string,
  params: VolcanoGraphParams,
): Promise<VolcanoGraphSettingsResult> {
  return apiFetch<VolcanoGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/volcano/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearVolcanoGraphSettings(
  tableId: number | string,
): Promise<VolcanoGraphSettingsResult> {
  return apiFetch<VolcanoGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/volcano/settings`,
    { method: "DELETE" },
  );
}

export function getContingencyGraphSettings(
  tableId: number | string,
): Promise<ContingencyGraphSettingsResult> {
  return apiFetch<ContingencyGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/contingency/settings`,
  );
}

export function saveContingencyGraphSettings(
  tableId: number | string,
  params: ContingencyGraphParams,
): Promise<ContingencyGraphSettingsResult> {
  return apiFetch<ContingencyGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/contingency/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearContingencyGraphSettings(
  tableId: number | string,
): Promise<ContingencyGraphSettingsResult> {
  return apiFetch<ContingencyGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/contingency/settings`,
    { method: "DELETE" },
  );
}

export function getSurvivalGraphSettings(
  tableId: number | string,
): Promise<SurvivalGraphSettingsResult> {
  return apiFetch<SurvivalGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/survival/settings`,
  );
}

export function saveSurvivalGraphSettings(
  tableId: number | string,
  params: SurvivalGraphParams,
): Promise<SurvivalGraphSettingsResult> {
  return apiFetch<SurvivalGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/survival/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearSurvivalGraphSettings(
  tableId: number | string,
): Promise<SurvivalGraphSettingsResult> {
  return apiFetch<SurvivalGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/survival/settings`,
    { method: "DELETE" },
  );
}

export function getPieGraphSettings(
  tableId: number | string,
): Promise<PieGraphSettingsResult> {
  return apiFetch<PieGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/pie/settings`,
  );
}

export function savePieGraphSettings(
  tableId: number | string,
  params: PieGraphParams,
): Promise<PieGraphSettingsResult> {
  return apiFetch<PieGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/pie/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearPieGraphSettings(
  tableId: number | string,
): Promise<PieGraphSettingsResult> {
  return apiFetch<PieGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/pie/settings`,
    { method: "DELETE" },
  );
}

export function getRocGraphSettings(
  tableId: number | string,
): Promise<RocGraphSettingsResult> {
  return apiFetch<RocGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/roc/settings`,
  );
}

export function saveRocGraphSettings(
  tableId: number | string,
  params: RocGraphParams,
): Promise<RocGraphSettingsResult> {
  return apiFetch<RocGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/roc/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearRocGraphSettings(
  tableId: number | string,
): Promise<RocGraphSettingsResult> {
  return apiFetch<RocGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/roc/settings`,
    { method: "DELETE" },
  );
}

export function getBlandAltmanGraphSettings(
  tableId: number | string,
): Promise<BlandAltmanGraphSettingsResult> {
  return apiFetch<BlandAltmanGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/bland-altman/settings`,
  );
}

export function saveBlandAltmanGraphSettings(
  tableId: number | string,
  params: BlandAltmanGraphParams,
): Promise<BlandAltmanGraphSettingsResult> {
  return apiFetch<BlandAltmanGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/bland-altman/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearBlandAltmanGraphSettings(
  tableId: number | string,
): Promise<BlandAltmanGraphSettingsResult> {
  return apiFetch<BlandAltmanGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/bland-altman/settings`,
    { method: "DELETE" },
  );
}

export interface SimpleLinearRegressionParams {
  confidence_level: number;
  alpha: number;
  predict_x?: number | null;
  refit_omitted_indices?: number[];
}

export interface SimpleLinearResidualPoint {
  x: number;
  fitted: number;
  residual: number;
  standardized_residual: number | null;
}

export interface SimpleLinearRegressionResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: SimpleLinearRegressionParams;
  x_column_index: number;
  x_column_title: string;
  y_results: {
    column_index: number;
    title: string;
    n_pairs: number;
    missing_pairs: number;
    non_numeric_pairs: number;
    x_title: string;
    correlation: {
      n: number;
      pearson_r: number | null;
      pearson_p_value: number | null;
      pearson_ci_lower: number | null;
      pearson_ci_upper: number | null;
      spearman_rho: number | null;
      spearman_p_value: number | null;
      note?: string | null;
    };
    regression: {
      available: boolean;
      n: number;
      slope: number | null;
      intercept: number | null;
      slope_standard_error: number | null;
      intercept_standard_error: number | null;
      slope_t: number | null;
      slope_p_value: number | null;
      intercept_t: number | null;
      intercept_p_value: number | null;
      slope_ci_lower: number | null;
      slope_ci_upper: number | null;
      intercept_ci_lower: number | null;
      intercept_ci_upper: number | null;
      r_squared: number | null;
      adjusted_r_squared: number | null;
      residual_standard_error: number | null;
      f_statistic: number | null;
      f_p_value: number | null;
      residual_degrees_of_freedom: number | null;
      note?: string | null;
    };
    lack_of_fit: {
      available: boolean;
      distinct_x: number | null;
      pure_error_ss: number | null;
      pure_error_df: number | null;
      pure_error_mean_square: number | null;
      lack_of_fit_ss: number | null;
      lack_of_fit_df: number | null;
      lack_of_fit_mean_square: number | null;
      f_statistic: number | null;
      p_value: number | null;
      note?: string | null;
    };
    prediction: {
      available: boolean;
      x: number;
      fitted: number | null;
      confidence_lower: number | null;
      confidence_upper: number | null;
      prediction_lower: number | null;
      prediction_upper: number | null;
      note?: string | null;
    } | null;
    diagnostics: {
      shapiro_wilk_statistic: number | null;
      shapiro_wilk_p_value: number | null;
      runs: number | null;
      expected_runs: number | null;
      runs_z: number | null;
      runs_p_value: number | null;
      residuals: number[];
    };
    influence: {
      available: boolean;
      points: {
        standardized_residual: number | null;
        leverage: number;
        cooks_distance: number | null;
        standardized_residual_flagged: boolean;
        cooks_distance_flagged: boolean;
        leverage_flagged: boolean;
      }[];
      standardized_residual_threshold: number | null;
      cooks_distance_threshold: number | null;
      leverage_threshold: number | null;
      note?: string | null;
    };
    residual_points: SimpleLinearResidualPoint[];
    refit_omitted_indices: number[];
    refit_regression: SimpleLinearRegressionResult["y_results"][number]["regression"] | null;
    refit_influence: SimpleLinearRegressionResult["y_results"][number]["influence"] | null;
    notes: string[];
  }[];
  checks: AssumptionCheck[];
  summary: string;
  residual_plot: FigurePayload | null;
}

export function computeSimpleLinearRegression(
  tableId: number | string,
  params: SimpleLinearRegressionParams,
): Promise<SimpleLinearRegressionResult> {
  return runAnalysisJob<SimpleLinearRegressionResult>(tableId, "simple-linear-regression", params);
}

export interface DemingRegressionParams {
  confidence_level: number;
  alpha: number;
  error_variance_ratio: number;
}

export interface DemingRegressionResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: DemingRegressionParams;
  x_column_index: number;
  x_column_title: string;
  y_column_index: number;
  y_column_title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  available: boolean;
  slope: number | null;
  intercept: number | null;
  slope_standard_error: number | null;
  intercept_standard_error: number | null;
  slope_ci_lower: number | null;
  slope_ci_upper: number | null;
  intercept_ci_lower: number | null;
  intercept_ci_upper: number | null;
  residual_degrees_of_freedom: number | null;
  note?: string | null;
  diagnostics: {
    shapiro_wilk_statistic: number | null;
    shapiro_wilk_p_value: number | null;
    runs: number | null;
    expected_runs: number | null;
    runs_z: number | null;
    runs_p_value: number | null;
    residuals: number[];
  };
  checks: AssumptionCheck[];
  summary: string;
}

export function computeDemingRegression(
  tableId: number | string,
  params: DemingRegressionParams,
): Promise<DemingRegressionResult> {
  return runAnalysisJob<DemingRegressionResult>(tableId, "deming-regression", params);
}

export interface CompareSlopesInterceptsParams {
  alpha: number;
}

export interface RegressionComparisonTest {
  available: boolean;
  f_statistic: number | null;
  df2: number | null;
  p_value: number | null;
  full_residual_sum_of_squares: number | null;
  reduced_residual_sum_of_squares: number | null;
  note?: string | null;
}

export interface CompareSlopesInterceptsResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: CompareSlopesInterceptsParams;
  x_column_index: number;
  x_column_title: string;
  lines: {
    column_index: number;
    title: string;
    n_pairs: number;
    missing_pairs: number;
    non_numeric_pairs: number;
    available: boolean;
    slope: number | null;
    intercept: number | null;
    residual_degrees_of_freedom: number | null;
    note?: string | null;
    diagnostics: {
      shapiro_wilk_statistic: number | null;
      shapiro_wilk_p_value: number | null;
      runs: number | null;
      expected_runs: number | null;
      runs_z: number | null;
      runs_p_value: number | null;
      residuals: number[];
    };
  }[];
  parallel_fit: {
    available: boolean;
    common_slope: number | null;
    intercepts: {
      title: string;
      intercept: number;
    }[];
    note?: string | null;
  };
  slope_test: RegressionComparisonTest;
  intercept_test: RegressionComparisonTest;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeCompareSlopesIntercepts(
  tableId: number | string,
  params: CompareSlopesInterceptsParams,
): Promise<CompareSlopesInterceptsResult> {
  return runAnalysisJob<CompareSlopesInterceptsResult>(
    tableId,
    "compare-slopes-intercepts",
    params,
  );
}

export interface MultipleLinearRegressionParams {
  confidence_level: number;
  alpha: number;
  refit_omitted_indices?: number[];
}

export interface MultipleLinearResidualPoint {
  fitted: number;
  leverage: number;
  residual: number;
  standardized_residual: number | null;
  cooks_distance: number | null;
  standardized_residual_flagged: boolean;
  cooks_distance_flagged: boolean;
  leverage_flagged: boolean;
}

export interface MultipleLinearRegressionResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: MultipleLinearRegressionParams;
  x_column_indices: number[];
  x_column_titles: string[];
  y_results: {
    column_index: number;
    title: string;
    n_rows: number;
    missing_rows: number;
    non_numeric_rows: number;
    regression: {
      available: boolean;
      n: number;
      predictor_count: number;
      residual_degrees_of_freedom: number | null;
      r_squared: number | null;
      adjusted_r_squared: number | null;
      residual_standard_error: number | null;
      f_statistic: number | null;
      f_p_value: number | null;
      vif_threshold: number | null;
      coefficients: {
        term: string;
        estimate: number | null;
        standard_error: number | null;
        t: number | null;
        p_value: number | null;
        ci_lower: number | null;
        ci_upper: number | null;
        vif: number | null;
      }[];
      note?: string | null;
    };
    diagnostics: {
      shapiro_wilk_statistic: number | null;
      shapiro_wilk_p_value: number | null;
      runs: number | null;
      expected_runs: number | null;
      runs_z: number | null;
      runs_p_value: number | null;
      residuals: number[];
    };
    influence: {
      available: boolean;
      standardized_residual_threshold: number | null;
      cooks_distance_threshold: number | null;
      leverage_threshold: number | null;
      note?: string | null;
    };
    residual_points: MultipleLinearResidualPoint[];
    refit_omitted_indices: number[];
    refit_regression: MultipleLinearRegressionResult["y_results"][number]["regression"] | null;
    refit_influence: MultipleLinearRegressionResult["y_results"][number]["influence"] | null;
    notes: string[];
  }[];
  checks: AssumptionCheck[];
  summary: string;
  residual_plot: FigurePayload | null;
}

export function computeMultipleLinearRegression(
  tableId: number | string,
  params: MultipleLinearRegressionParams,
): Promise<MultipleLinearRegressionResult> {
  return runAnalysisJob<MultipleLinearRegressionResult>(tableId, "multiple-linear-regression", params);
}

export interface LogisticRegressionReferenceLevel {
  column_index: number;
  level: string;
}

export interface LogisticRegressionParams {
  outcome_column: number;
  predictor_columns: number[];
  reference_levels: LogisticRegressionReferenceLevel[];
  confidence_level: number;
  alpha: number;
}

export interface LogisticOutcome {
  column_index: number;
  column: string;
  levels: string[];
  reference_level: string;
  event_level: string;
}

export interface LogisticPredictor {
  column_index: number;
  column: string;
  coding: "numeric" | "categorical";
  levels: string[];
  reference_level: string | null;
}

export interface LogisticCoefficient {
  term: string;
  column_index: number | null;
  column: string | null;
  coding: "numeric" | "categorical" | null;
  level: string | null;
  reference_level: string | null;
  estimate: number;
  standard_error: number;
  z: number;
  p_value: number;
  ci_lower: number;
  ci_upper: number;
  odds_ratio: number;
  or_ci_lower: number;
  or_ci_upper: number;
}

export interface LogisticRegressionResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: LogisticRegressionParams;
  outcome: LogisticOutcome;
  predictors: LogisticPredictor[];
  available: boolean;
  note: string | null;
  n_rows_used: number;
  n_rows_excluded: number;
  n_events: number;
  n_non_events: number;
  residual_degrees_of_freedom: number | null;
  coefficients: LogisticCoefficient[];
  log_likelihood: number | null;
  null_log_likelihood: number | null;
  null_deviance: number | null;
  residual_deviance: number | null;
  aic: number | null;
  mcfadden_r2: number | null;
  overall: {
    statistic: number | null;
    df: number | null;
    p_value: number | null;
  };
  checks: AssumptionCheck[];
  summary: string;
}

export function computeLogisticRegression(
  tableId: number | string,
  params: LogisticRegressionParams,
): Promise<LogisticRegressionResult> {
  return runAnalysisJob<LogisticRegressionResult>(tableId, "logistic-regression", params);
}

export interface PoissonRegressionReferenceLevel {
  column_index: number;
  level: string;
}

export interface PoissonRegressionParams {
  outcome_column: number;
  predictor_columns: number[];
  reference_levels: PoissonRegressionReferenceLevel[];
  confidence_level: number;
  alpha: number;
}

export interface PoissonOutcome {
  column_index: number;
  column: string;
  min_count: number;
  max_count: number;
}

export interface PoissonPredictor {
  column_index: number;
  column: string;
  coding: "numeric" | "categorical";
  levels: string[];
  reference_level: string | null;
}

export interface PoissonCoefficient {
  term: string;
  column_index: number | null;
  column: string | null;
  coding: "numeric" | "categorical" | null;
  level: string | null;
  reference_level: string | null;
  estimate: number;
  standard_error: number;
  z: number;
  p_value: number;
  ci_lower: number;
  ci_upper: number;
  rate_ratio: number;
  rr_ci_lower: number;
  rr_ci_upper: number;
}

export interface PoissonRegressionResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: PoissonRegressionParams;
  outcome: PoissonOutcome;
  predictors: PoissonPredictor[];
  available: boolean;
  note: string | null;
  n_rows_used: number;
  n_rows_excluded: number;
  total_count: number;
  zero_count: number;
  residual_degrees_of_freedom: number | null;
  coefficients: PoissonCoefficient[];
  log_likelihood: number | null;
  null_log_likelihood: number | null;
  null_deviance: number | null;
  residual_deviance: number | null;
  aic: number | null;
  mcfadden_r2: number | null;
  overall: {
    statistic: number | null;
    df: number | null;
    p_value: number | null;
  };
  checks: AssumptionCheck[];
  summary: string;
}

export function computePoissonRegression(
  tableId: number | string,
  params: PoissonRegressionParams,
): Promise<PoissonRegressionResult> {
  return runAnalysisJob<PoissonRegressionResult>(tableId, "poisson-regression", params);
}

export interface PcaParams {
  column_indices: number[];
  components: number;
  parallel_analysis: boolean;
  parallel_replicates: number;
  parallel_percentile: number;
  seed: number;
}

export interface PcaVariableSummary {
  column_index: number;
  column: string;
  mean: number;
  standard_deviation: number;
}

export interface PcaEigenvalue {
  component: number;
  eigenvalue: number;
  proportion_of_variance: number;
  cumulative_proportion: number;
  kaiser_retained: boolean;
  parallel_retained: boolean | null;
}

export interface PcaKaiser {
  threshold: number;
  retained_components: number;
}

export interface PcaParallelAnalysis {
  available: boolean;
  replicates: number;
  percentile: number;
  seed: number;
  thresholds: number[];
  retained_components: number | null;
  note: string | null;
}

export interface PcaVariableLoading {
  column_index: number;
  column: string;
  loading: number;
}

export interface PcaComponentLoadings {
  component: number;
  loadings: PcaVariableLoading[];
}

export interface PcaScore {
  row_index: number;
  scores: number[];
}

export interface PcaResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: PcaParams;
  available: boolean;
  note: string | null;
  n_rows_used: number;
  n_rows_excluded: number;
  column_indices: number[];
  column_titles: string[];
  available_components: number;
  reported_components: number;
  kaiser: PcaKaiser;
  parallel_analysis: PcaParallelAnalysis;
  variables: PcaVariableSummary[];
  eigenvalues: PcaEigenvalue[];
  loadings: PcaComponentLoadings[];
  scores: PcaScore[];
  checks: AssumptionCheck[];
  summary: string;
  scree_plot: FigurePayload | null;
  loadings_plot: FigurePayload | null;
  biplot: FigurePayload | null;
}

export function computePca(
  tableId: number | string,
  params: PcaParams,
): Promise<PcaResult> {
  return runAnalysisJob<PcaResult>(tableId, "pca", params);
}

export interface NWayAnovaParams {
  response_column: number;
  factor_columns: number[];
  alpha: number;
}

export interface NWayAnovaFactor {
  column_index: number;
  column: string;
  levels: string[];
  means: (number | null)[];
}

export interface NWayAnovaEffect {
  source: string;
  factor_indices: number[];
  ss: number | null;
  df: number | null;
  ms: number | null;
  statistic: number | null;
  p_value: number | null;
  partial_eta_squared: number | null;
}

export interface NWayAnovaCellSummary {
  level_indices: number[];
  levels: string[];
  n: number;
  mean: number | null;
  sd: number | null;
}

export interface NWayAnovaResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NWayAnovaParams;
  response_column: number;
  response_title: string;
  factors: NWayAnovaFactor[];
  n_rows_used: number;
  n_rows_excluded: number;
  cell_summaries: NWayAnovaCellSummary[];
  effects: NWayAnovaEffect[];
  residual_normality: NormalityTest;
  homogeneity: OneWayAnovaHomogeneity;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNWayAnova(
  tableId: number | string,
  params: NWayAnovaParams,
): Promise<NWayAnovaResult> {
  return runAnalysisJob<NWayAnovaResult>(tableId, "n-way-anova", params);
}

export type NWayAnovaMeansWeight = "proportional";

export interface NWayAnovaMeansParams {
  response_column: number;
  factor_columns: number[];
  margins: number[][];
  confidence_level: number;
  weights: NWayAnovaMeansWeight;
}

export interface NWayAnovaMeansFactor {
  column_index: number;
  column: string;
  levels: string[];
}

export interface NWayAnovaAdjustedMean {
  margin_index: number;
  source: string;
  factor_indices: number[];
  level_indices: number[];
  levels: string[];
  available: boolean;
  estimate: number | null;
  standard_error: number | null;
  df: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  note: string | null;
}

export interface NWayAnovaMeansResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NWayAnovaMeansParams;
  response_column: number;
  response_title: string;
  factors: NWayAnovaMeansFactor[];
  n_rows_used: number;
  n_rows_excluded: number;
  residual_df: number;
  residual_ms: number | null;
  means: NWayAnovaAdjustedMean[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNWayAnovaMeans(
  tableId: number | string,
  params: NWayAnovaMeansParams,
): Promise<NWayAnovaMeansResult> {
  return runAnalysisJob<NWayAnovaMeansResult>(tableId, "n-way-anova-means", params);
}

export type NWayAnovaComparisonAdjustment = "holm";
export type NWayAnovaComparisonsWeight = "proportional";

export interface NWayAnovaComparisonRequest {
  margin: number[];
  by: number[];
}

export interface NWayAnovaComparisonsParams {
  response_column: number;
  factor_columns: number[];
  requests: NWayAnovaComparisonRequest[];
  confidence_level: number;
  weights: NWayAnovaComparisonsWeight;
  adjustment: NWayAnovaComparisonAdjustment;
}

export interface NWayAnovaComparisonsFactor {
  column_index: number;
  column: string;
  levels: string[];
}

export interface NWayAnovaComparison {
  comparison_index: number;
  request_index: number;
  source: string;
  by_source: string | null;
  margin: number[];
  by: number[];
  margin_level_indices_a: number[];
  margin_level_indices_b: number[];
  margin_levels_a: string[];
  margin_levels_b: string[];
  by_level_indices: number[];
  by_levels: string[];
  available: boolean;
  estimate: number | null;
  standard_error: number | null;
  df: number | null;
  t_statistic: number | null;
  p_value: number | null;
  p_value_adjusted: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  note: string | null;
}

export interface NWayAnovaAdjustmentSummary {
  method: NWayAnovaComparisonAdjustment;
  total_comparisons: number;
  available_comparisons: number;
  unavailable_comparisons: number;
  family_count: number;
  max_family_size: number;
}

export interface NWayAnovaComparisonsResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NWayAnovaComparisonsParams;
  response_column: number;
  response_title: string;
  factors: NWayAnovaComparisonsFactor[];
  n_rows_used: number;
  n_rows_excluded: number;
  residual_df: number;
  residual_ms: number | null;
  comparisons: NWayAnovaComparison[];
  adjustment: NWayAnovaAdjustmentSummary;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNWayAnovaComparisons(
  tableId: number | string,
  params: NWayAnovaComparisonsParams,
): Promise<NWayAnovaComparisonsResult> {
  return runAnalysisJob<NWayAnovaComparisonsResult>(
    tableId,
    "n-way-anova-comparisons",
    params,
  );
}

export interface NWayAnovaMeansGraphParams {
  analysis: NWayAnovaMeansParams;
  show_comparison_brackets: boolean;
  bracket_by: number[];
  only_significant_brackets: boolean;
  alpha: number;
  style: GraphStyle;
}

export interface NWayAnovaMeansGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NWayAnovaMeansGraphParams;
  response_title: string;
  factors: NWayAnovaMeansFactor[];
  margin_source: string;
  categories: string[];
  figure: FigurePayload;
  brackets: SignificanceBracket[];
  notes: string[];
}

export interface NWayAnovaMeansGraphSettingsResult {
  table_id: number;
  params: NWayAnovaMeansGraphParams;
  saved: boolean;
}

export function computeNWayAnovaMeansGraph(
  tableId: number | string,
  params: NWayAnovaMeansGraphParams,
): Promise<NWayAnovaMeansGraphResult> {
  return apiFetch<NWayAnovaMeansGraphResult>(
    `/api/tables/${tableId}/graphs/n-way-anova-means`,
    { method: "POST", body: JSON.stringify(params) },
  );
}

export function exportNWayAnovaMeansGraph(
  tableId: number | string,
  graph: NWayAnovaMeansGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/n-way-anova-means/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function getNWayAnovaMeansGraphSettings(
  tableId: number | string,
): Promise<NWayAnovaMeansGraphSettingsResult> {
  return apiFetch<NWayAnovaMeansGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/n-way-anova-means/settings`,
  );
}

export function saveNWayAnovaMeansGraphSettings(
  tableId: number | string,
  params: NWayAnovaMeansGraphParams,
): Promise<NWayAnovaMeansGraphSettingsResult> {
  return apiFetch<NWayAnovaMeansGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/n-way-anova-means/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearNWayAnovaMeansGraphSettings(
  tableId: number | string,
): Promise<NWayAnovaMeansGraphSettingsResult> {
  return apiFetch<NWayAnovaMeansGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/n-way-anova-means/settings`,
    { method: "DELETE" },
  );
}

export type BubbleGraphStyle = GraphStyle;
export type BubbleColorPalette =
  | "viridis"
  | "plasma"
  | "inferno"
  | "magma"
  | "cividis"
  | "blues"
  | "rdbu"
  | "rdylgn"
  | "spectral"
  | "bluered";
export type BubbleAxisScale = "linear" | "log";
export type BubbleColorColumnType = "auto" | "numeric" | "categorical";
export type BubbleLabelSource = "none" | "column" | "row" | "case";
export type BubbleLabelPosition = "above" | "right" | "below" | "left";
export type BubbleLabelOverlapMode = "show" | "stagger" | "hide";
export type BubbleSizeLegendPosition =
  | "auto"
  | "top_left"
  | "top_right"
  | "bottom_left"
  | "bottom_right";

export interface BubbleGraphParams {
  x_column: number;
  y_column: number;
  size_column: number | null;
  color_column: number | null;
  x_error_column: number | null;
  x_error_lower_column: number | null;
  x_error_upper_column: number | null;
  y_error_column: number | null;
  y_error_lower_column: number | null;
  y_error_upper_column: number | null;
  color_column_type: BubbleColorColumnType;
  show_size_legend: boolean;
  size_legend_position: BubbleSizeLegendPosition;
  x_axis_scale: BubbleAxisScale;
  y_axis_scale: BubbleAxisScale;
  x_reference_lines: number[];
  y_reference_lines: number[];
  x_axis_min: number | null;
  x_axis_max: number | null;
  y_axis_min: number | null;
  y_axis_max: number | null;
  bubble_min_size: number;
  bubble_max_size: number;
  bubble_opacity: number;
  bubble_outline_color: string;
  bubble_outline_width: number;
  size_range_min: number | null;
  size_range_max: number | null;
  color_palette: BubbleColorPalette;
  category_order: string[];
  category_colors: Record<string, string>;
  color_min: number | null;
  color_max: number | null;
  color_midpoint: number | null;
  colorbar_title: string;
  label_source: BubbleLabelSource;
  label_column: number | null;
  label_position: BubbleLabelPosition;
  label_overlap_mode: BubbleLabelOverlapMode;
  trend_line: "none" | "linear" | "linear_by_category";
  trend_line_confidence_level: number;
  trend_line_standardized_residual_threshold: number;
  trend_line_weighted_by_size: boolean;
  trend_line_refit_omitting_flagged: boolean;
  trend_line_refit_max_rounds: number;
  style: BubbleGraphStyle;
}

export interface BubbleTrendInfluencePoint {
  standardized_residual: number | null;
  leverage: number;
  cooks_distance: number | null;
  standardized_residual_flagged: boolean;
  cooks_distance_flagged: boolean;
  leverage_flagged: boolean;
}

export interface BubbleTrendInfluenceDiagnostics {
  available: boolean;
  points: BubbleTrendInfluencePoint[];
  standardized_residual_threshold: number | null;
  cooks_distance_threshold: number | null;
  leverage_threshold: number | null;
  note: string | null;
}

export interface BubbleTrendLineResult {
  label: string;
  slope: number;
  intercept: number;
  r_squared: number | null;
  p_value: number | null;
  slope_stderr: number | null;
  intercept_stderr: number | null;
  slope_ci_lower: number | null;
  slope_ci_upper: number | null;
  intercept_ci_lower: number | null;
  intercept_ci_upper: number | null;
  point_count: number;
  residual_sum_of_squares: number | null;
  residual_standard_error: number | null;
  residual_degrees_of_freedom: number | null;
  influence: BubbleTrendInfluenceDiagnostics;
  confidence_level: number;
}

export interface BubbleTrendRefitStats {
  slope: number | null;
  intercept: number | null;
  r_squared: number | null;
  point_count: number;
}

export interface BubbleTrendRefitComparison {
  label: string;
  omitted_indices: number[];
  original: BubbleTrendRefitStats;
  refit: BubbleTrendRefitStats;
}

export interface BubbleGraphResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: BubbleGraphParams;
  x_column_index: number;
  x_column_title: string;
  y_column_index: number;
  y_column_title: string;
  figure: FigurePayload;
  notes: string[];
  trend_line_results: BubbleTrendLineResult[];
  trend_line_refit_comparisons: BubbleTrendRefitComparison[];
  influence_plot: FigurePayload | null;
}

export interface BubbleGraphSettingsResult {
  table_id: number;
  params: BubbleGraphParams;
  saved: boolean;
}

export function computeBubbleGraph(
  tableId: number | string,
  params: BubbleGraphParams,
): Promise<BubbleGraphResult> {
  return apiFetch<BubbleGraphResult>(`/api/tables/${tableId}/graphs/bubble`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function exportBubbleGraph(
  tableId: number | string,
  graph: BubbleGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/bubble/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function exportBubbleInfluenceGraph(
  tableId: number | string,
  graph: BubbleGraphParams,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/tables/${tableId}/graphs/bubble/influence/export`,
    {
      method: "POST",
      body: JSON.stringify({ graph, export: exportParams }),
    },
    `graph.${exportParams.format}`,
  );
}

export function getBubbleGraphSettings(
  tableId: number | string,
): Promise<BubbleGraphSettingsResult> {
  return apiFetch<BubbleGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/bubble/settings`,
  );
}

export function saveBubbleGraphSettings(
  tableId: number | string,
  params: BubbleGraphParams,
): Promise<BubbleGraphSettingsResult> {
  return apiFetch<BubbleGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/bubble/settings`,
    { method: "PUT", body: JSON.stringify(params) },
  );
}

export function clearBubbleGraphSettings(
  tableId: number | string,
): Promise<BubbleGraphSettingsResult> {
  return apiFetch<BubbleGraphSettingsResult>(
    `/api/tables/${tableId}/graphs/bubble/settings`,
    { method: "DELETE" },
  );
}

export type NonlinearCiMethod = "wald" | "profile";

export type NonlinearRobustMethod = "none" | "rout";

export interface CustomEquation {
  expression: string;
  parameters: string[];
}

export interface NonlinearRegressionParams {
  equation: NonlinearEquation;
  custom_equation?: CustomEquation | null;
  confidence_level: number;
  alpha: number;
  initial_values?: Record<string, number> | null;
  fixed_values?: Record<string, number> | null;
  bounds?: Record<string, NonlinearParameterBounds> | null;
  shared_parameters?: string[] | null;
  interpolation_y?: number[] | null;
  weight_by?: NonlinearWeightBy;
  ci_method?: NonlinearCiMethod;
  robust_method?: NonlinearRobustMethod;
  rout_q?: number;
}

export interface NonlinearParameterResult {
  name: string;
  estimate: number | null;
  standard_error: number | null;
  t: number | null;
  p_value: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  fixed: boolean;
}

export interface NonlinearDiagnostics {
  shapiro_wilk_statistic: number | null;
  shapiro_wilk_p_value: number | null;
  runs: number | null;
  expected_runs: number | null;
  runs_z: number | null;
  runs_p_value: number | null;
  residuals: number[];
}

export interface NonlinearBandPoint {
  x: number;
  lower: number;
  upper: number;
}

export interface NonlinearCurvePoint {
  x: number;
  y: number;
}

export interface NonlinearResidualPoint {
  x: number;
  fitted: number;
  residual: number;
  standardized_residual: number;
}

export interface NonlinearInterpolationResult {
  target_y: number;
  x: number;
  ci_lower: number | null;
  ci_upper: number | null;
}

export interface NonlinearRobustParameter {
  name: string;
  estimate: number;
}

export interface NonlinearOutlierPoint {
  row_index: number;
  x: number;
  y: number;
  robust_residual: number;
  tested: boolean;
  t_ratio: number | null;
  p_value: number | null;
  threshold: number | null;
  is_outlier: boolean;
}

export interface NonlinearRoutResult {
  q: number;
  df: number;
  rsdr: number;
  tested_count: number;
  outlier_count: number;
  kept_n: number;
  robust_parameters: NonlinearRobustParameter[];
  points: NonlinearOutlierPoint[];
}

export interface NonlinearFitResult {
  available: boolean;
  equation: NonlinearEquation;
  equation_label: string;
  formula: string;
  n: number;
  parameter_count: number;
  fitted_parameter_count: number;
  residual_degrees_of_freedom: number | null;
  initial_values: Record<string, number>;
  parameters: NonlinearParameterResult[];
  r_squared: number | null;
  adjusted_r_squared: number | null;
  residual_standard_error: number | null;
  curve: NonlinearCurvePoint[];
  confidence_band: NonlinearBandPoint[];
  prediction_band: NonlinearBandPoint[];
  rout?: NonlinearRoutResult | null;
  residual_points: NonlinearResidualPoint[];
  interpolations: NonlinearInterpolationResult[];
  note?: string | null;
}

export interface NonlinearRegressionYResult {
  column_index: number;
  title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  weighted_out_pairs: number;
  domain_out_pairs: number;
  x_title: string;
  fit: NonlinearFitResult;
  diagnostics: NonlinearDiagnostics;
}

export interface NonlinearGlobalFitResult {
  available: boolean;
  equation: NonlinearEquation;
  equation_label: string;
  formula: string;
  n: number;
  y_count: number;
  parameter_count: number;
  fitted_parameter_count: number;
  residual_degrees_of_freedom: number | null;
  initial_values: Record<string, number>;
  parameters: NonlinearParameterResult[];
  r_squared: number | null;
  adjusted_r_squared: number | null;
  residual_standard_error: number | null;
  note?: string | null;
}

export interface NonlinearGlobalYResult {
  column_index: number;
  title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  weighted_out_pairs: number;
  domain_out_pairs: number;
  x_title: string;
  initial_values: Record<string, number>;
  parameters: NonlinearParameterResult[];
  r_squared: number | null;
  curve: NonlinearCurvePoint[];
  confidence_band: NonlinearBandPoint[];
  prediction_band: NonlinearBandPoint[];
  residual_points: NonlinearResidualPoint[];
  interpolations: NonlinearInterpolationResult[];
  diagnostics: NonlinearDiagnostics;
}

export interface NonlinearRegressionResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NonlinearRegressionParams;
  x_column_index: number;
  x_column_title: string;
  y_results: NonlinearRegressionYResult[];
  global_fit: NonlinearGlobalFitResult | null;
  global_y_results: NonlinearGlobalYResult[];
  checks: AssumptionCheck[];
  summary: string;
  global_plot: FigurePayload | null;
  residual_plot: FigurePayload | null;
}

export function computeNonlinearRegression(
  tableId: number | string,
  params: NonlinearRegressionParams,
): Promise<NonlinearRegressionResult> {
  return runAnalysisJob<NonlinearRegressionResult>(tableId, "nonlinear-regression", params);
}

export interface NonlinearParameterComparisonParams {
  equation: NonlinearEquation;
  parameter: string;
  custom_equation?: CustomEquation | null;
  initial_values?: Record<string, number> | null;
  fixed_values?: Record<string, number> | null;
  bounds?: Record<string, NonlinearParameterBounds> | null;
  confidence_level: number;
  alpha: number;
}

export interface NonlinearParameterComparisonDiagnostics {
  shapiro_wilk_statistic: number | null;
  shapiro_wilk_p_value: number | null;
  runs: number | null;
  expected_runs: number | null;
  runs_z: number | null;
  runs_p_value: number | null;
  residuals: number[];
}

export interface NonlinearParameterComparisonFit {
  available: boolean;
  equation: NonlinearEquation;
  equation_label: string;
  formula: string;
  n: number;
  fitted_parameter_count: number;
  residual_degrees_of_freedom: number | null;
  parameters: NonlinearParameterResult[];
  r_squared: number | null;
  residual_standard_error: number | null;
  note?: string | null;
}

export interface NonlinearParameterComparisonDataset {
  column_index: number;
  title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  fit: NonlinearParameterComparisonFit;
  diagnostics: NonlinearParameterComparisonDiagnostics;
}

export interface NonlinearParameterComparisonTest {
  available: boolean;
  estimate_a: number | null;
  standard_error_a: number | null;
  df_a: number | null;
  estimate_b: number | null;
  standard_error_b: number | null;
  df_b: number | null;
  difference: number | null;
  standard_error_difference: number | null;
  t: number | null;
  df: number | null;
  p_value: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  note?: string | null;
}

export interface NonlinearParameterComparisonResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NonlinearParameterComparisonParams;
  x_column_index: number;
  x_column_title: string;
  datasets: NonlinearParameterComparisonDataset[];
  comparison: NonlinearParameterComparisonTest;
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNonlinearParameterComparison(
  tableId: number | string,
  params: NonlinearParameterComparisonParams,
): Promise<NonlinearParameterComparisonResult> {
  return runAnalysisJob<NonlinearParameterComparisonResult>(
    tableId,
    "nonlinear-parameter-comparison",
    params,
  );
}

export type NonlinearNestedRelation = "none" | "a_in_b" | "b_in_a";
export type NonlinearPreferredModel = "a" | "b" | "tie";

export interface NonlinearModelSpec {
  equation: NonlinearEquation;
  initial_values?: Record<string, number> | null;
  fixed_values?: Record<string, number> | null;
  bounds?: Record<string, NonlinearParameterBounds> | null;
  custom_equation?: CustomEquation | null;
}

export interface NonlinearModelComparisonParams {
  model_a: NonlinearModelSpec;
  model_b: NonlinearModelSpec;
  nested: NonlinearNestedRelation;
  weight_by: NonlinearWeightBy;
  confidence_level: number;
  alpha: number;
}

export interface NonlinearModelComparisonFit {
  available: boolean;
  equation: NonlinearEquation;
  equation_label: string;
  formula: string;
  n: number;
  parameter_count: number;
  fitted_parameter_count: number;
  residual_degrees_of_freedom: number | null;
  initial_values: Record<string, number>;
  parameters: NonlinearParameterResult[];
  curve: NonlinearCurvePoint[];
  residual_points: NonlinearResidualPoint[];
  rss: number | null;
  r_squared: number | null;
  adjusted_r_squared: number | null;
  residual_standard_error: number | null;
  aic: number | null;
  aicc: number | null;
  note?: string | null;
}

export interface NonlinearAiccComparison {
  available: boolean;
  delta_aicc_a: number | null;
  delta_aicc_b: number | null;
  akaike_weight_a: number | null;
  akaike_weight_b: number | null;
  preferred: NonlinearPreferredModel | null;
  note?: string | null;
}

export interface NonlinearNestedFResult {
  available: boolean;
  f: number | null;
  df_numerator: number | null;
  df_denominator: number | null;
  p_value: number | null;
  note?: string | null;
}

export interface NonlinearModelComparisonYResult {
  column_index: number;
  title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  weighted_out_pairs: number;
  domain_out_pairs: number;
  x_title: string;
  observations: NonlinearCurvePoint[];
  model_a: NonlinearModelComparisonFit;
  model_b: NonlinearModelComparisonFit;
  aicc_comparison: NonlinearAiccComparison;
  extra_sum_of_squares_f: NonlinearNestedFResult;
}

export interface NonlinearModelComparisonResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NonlinearModelComparisonParams;
  x_column_index: number;
  x_column_title: string;
  y_results: NonlinearModelComparisonYResult[];
  checks: AssumptionCheck[];
  summary: string;
  plot: FigurePayload | null;
  residual_plot: FigurePayload | null;
}

export function computeNonlinearModelComparison(
  tableId: number | string,
  params: NonlinearModelComparisonParams,
): Promise<NonlinearModelComparisonResult> {
  return runAnalysisJob<NonlinearModelComparisonResult>(tableId, "nonlinear-model-comparison", params);
}

export interface GlobalNonlinearModelSpec {
  equation: NonlinearEquation;
  shared_parameters: string[];
  initial_values?: Record<string, number> | null;
  fixed_values?: Record<string, number> | null;
  bounds?: Record<string, NonlinearParameterBounds> | null;
  custom_equation?: CustomEquation | null;
}

export interface GlobalNonlinearModelComparisonParams {
  model_a: GlobalNonlinearModelSpec;
  model_b: GlobalNonlinearModelSpec;
  nested: NonlinearNestedRelation;
  weight_by: NonlinearWeightBy;
  confidence_level: number;
  alpha: number;
}

export interface GlobalComparisonYResult {
  column_index: number;
  title: string;
  n_pairs: number;
  missing_pairs: number;
  non_numeric_pairs: number;
  weighted_out_pairs: number;
  domain_out_pairs: number;
  x_title: string;
  initial_values: Record<string, number>;
  parameters: NonlinearParameterResult[];
  curve: NonlinearCurvePoint[];
  residual_points: NonlinearResidualPoint[];
  r_squared: number | null;
  diagnostics: NonlinearDiagnostics;
}

export interface GlobalComparisonFit {
  available: boolean;
  equation: NonlinearEquation;
  equation_label: string;
  formula: string;
  n: number;
  y_count: number;
  parameter_count: number;
  fitted_parameter_count: number;
  residual_degrees_of_freedom: number | null;
  initial_values: Record<string, number>;
  parameters: NonlinearParameterResult[];
  rss: number | null;
  r_squared: number | null;
  adjusted_r_squared: number | null;
  residual_standard_error: number | null;
  aic: number | null;
  aicc: number | null;
  note?: string | null;
  y_results: GlobalComparisonYResult[];
}

export interface GlobalComparisonObservedSeries {
  column_index: number;
  title: string;
  points: NonlinearCurvePoint[];
}

export interface GlobalNonlinearModelComparisonResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: GlobalNonlinearModelComparisonParams;
  x_column_index: number;
  x_column_title: string;
  observations: GlobalComparisonObservedSeries[];
  model_a: GlobalComparisonFit;
  model_b: GlobalComparisonFit;
  aicc_comparison: NonlinearAiccComparison;
  extra_sum_of_squares_f: NonlinearNestedFResult;
  checks: AssumptionCheck[];
  summary: string;
  plot: FigurePayload | null;
  residual_plot: FigurePayload | null;
}

export function computeGlobalNonlinearModelComparison(
  tableId: number | string,
  params: GlobalNonlinearModelComparisonParams,
): Promise<GlobalNonlinearModelComparisonResult> {
  return runAnalysisJob<GlobalNonlinearModelComparisonResult>(tableId, "global-nonlinear-model-comparison", params);
}

export interface SavedAnalysisSummary {
  id: number;
  table_id: number;
  analysis_key: string;
  analysis_label: string;
  title: string;
  summary: string;
  pinned: boolean;
  stale: boolean;
  pinned_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SavedAnalysisDetail extends SavedAnalysisSummary {
  params: Record<string, unknown>;
  result: Record<string, unknown>;
}

export interface SavedAnalysisCreateRequest {
  analysis_key: string;
  title?: string;
  params: object;
  pinned: boolean;
}

export interface SavedAnalysisUpdateRequest {
  title?: string;
  pinned?: boolean;
}

export function listSavedAnalyses(
  tableId: number | string,
): Promise<SavedAnalysisSummary[]> {
  return apiFetch<SavedAnalysisSummary[]>(`/api/tables/${tableId}/saved-analyses`);
}

export function createSavedAnalysis(
  tableId: number | string,
  payload: SavedAnalysisCreateRequest,
): Promise<SavedAnalysisSummary> {
  return apiFetch<SavedAnalysisSummary>(`/api/tables/${tableId}/saved-analyses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getSavedAnalysis(id: number): Promise<SavedAnalysisDetail> {
  return apiFetch<SavedAnalysisDetail>(`/api/saved-analyses/${id}`);
}

export function updateSavedAnalysis(
  id: number,
  payload: SavedAnalysisUpdateRequest,
): Promise<SavedAnalysisSummary> {
  return apiFetch<SavedAnalysisSummary>(`/api/saved-analyses/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function recomputeSavedAnalysis(id: number): Promise<SavedAnalysisSummary> {
  return apiFetch<SavedAnalysisSummary>(`/api/saved-analyses/${id}/recompute`, {
    method: "POST",
  });
}

export function deleteSavedAnalysis(id: number): Promise<void> {
  return apiFetch<void>(`/api/saved-analyses/${id}`, { method: "DELETE" });
}

export interface SavedAnalysisRecomputeItem {
  id: number;
  title: string;
  analysis_key: string;
  analysis_label: string;
  status: "recomputed" | "failed" | "skipped";
  stale: boolean;
  changed: boolean;
  changed_sections: string[];
  previous_summary: string;
  summary: string;
  error: string | null;
  skip_reason: "changed" | "deleted" | null;
}

export interface SavedAnalysisRecomputeJob {
  table_id: number;
  status: "running" | "completed" | "failed" | "cancelled";
  total_stale: number;
  processed: number;
  recomputed: number;
  failed: number;
  skipped: number;
  changed: number;
  undo_available: boolean;
  cancel_requested: boolean;
  items: SavedAnalysisRecomputeItem[];
  error: string | null;
}

export function recomputeStaleSavedAnalyses(
  tableId: number | string,
): Promise<SavedAnalysisRecomputeJob> {
  return apiFetch<SavedAnalysisRecomputeJob>(
    `/api/tables/${tableId}/saved-analyses/recompute-stale`,
    { method: "POST" },
  );
}

export async function getStaleRecomputeJob(
  tableId: number | string,
): Promise<SavedAnalysisRecomputeJob | null> {
  try {
    return await apiFetch<SavedAnalysisRecomputeJob>(
      `/api/tables/${tableId}/saved-analyses/recompute-stale`,
    );
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export function cancelStaleSavedAnalyses(
  tableId: number | string,
): Promise<SavedAnalysisRecomputeJob> {
  return apiFetch<SavedAnalysisRecomputeJob>(
    `/api/tables/${tableId}/saved-analyses/recompute-stale/cancel`,
    { method: "POST" },
  );
}

export interface SavedAnalysisRecomputeUndoResult {
  table_id: number;
  restored: number;
  skipped: number;
}

export function undoStaleSavedAnalyses(
  tableId: number | string,
): Promise<SavedAnalysisRecomputeUndoResult> {
  return apiFetch<SavedAnalysisRecomputeUndoResult>(
    `/api/tables/${tableId}/saved-analyses/recompute-stale/undo`,
    { method: "POST" },
  );
}

export interface ProjectLayout {
  id: number;
  project_id: number;
  name: string;
  spec: LayoutSpec;
  created_at: string;
  updated_at: string;
}

export interface LayoutPanel {
  row: number;
  col: number;
  rowspan: number;
  colspan: number;
  table_id: number;
  graph_family: string;
}

export interface LayoutSpec {
  rows: number;
  columns: number;
  panels: LayoutPanel[];
}

export function listLayouts(projectId: number | string): Promise<ProjectLayout[]> {
  return apiFetch<ProjectLayout[]>(`/api/projects/${projectId}/layouts`);
}

export function createLayout(
  projectId: number,
  payload: { name: string; spec: LayoutSpec },
): Promise<ProjectLayout> {
  return apiFetch<ProjectLayout>(`/api/projects/${projectId}/layouts`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getLayout(id: number): Promise<ProjectLayout> {
  return apiFetch<ProjectLayout>(`/api/layouts/${id}`);
}

export function updateLayout(
  id: number,
  payload: { name?: string; spec?: LayoutSpec },
): Promise<ProjectLayout> {
  return apiFetch<ProjectLayout>(`/api/layouts/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteLayout(id: number): Promise<void> {
  return apiFetch<void>(`/api/layouts/${id}`, { method: "DELETE" });
}

export function exportLayout(
  layoutId: number | string,
  exportParams: GraphExportParams,
): Promise<GraphExportFile> {
  return apiFetchFile(
    `/api/layouts/${layoutId}/export`,
    {
      method: "POST",
      body: JSON.stringify(exportParams),
    },
    `layout.${exportParams.format}`,
  );
}

export type PowerTTestType = "one_sample" | "paired" | "two_sample";
export type PowerTTestAlternative = "two_sided" | "less" | "greater";

export interface PowerTTestParams {
  test_type: PowerTTestType;
  alternative: PowerTTestAlternative;
  alpha: number;
  effect_size: number;
  n?: number | null;
  power?: number | null;
  strict: boolean;
}

export interface PowerTTestResult {
  solved_for: string;
  test_type: PowerTTestType;
  alternative: PowerTTestAlternative;
  alpha: number;
  effect_size: number;
  n: number | null;
  power: number | null;
  df: number | null;
  ncp: number | null;
  critical_value: number | null;
  checks: AssumptionCheck[];
  summary: string;
}

export function computePowerTTest(
  projectId: number | string,
  params: PowerTTestParams,
): Promise<PowerTTestResult> {
  return apiFetch<PowerTTestResult>(`/api/projects/${projectId}/power/t-test`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export type PowerChiSquareParams = {
  effect_size: number;
  df: number;
  alpha: number;
  n?: number | null;
  power?: number | null;
};

export interface PowerChiSquareResult {
  solved_for: string;
  effect_size: number;
  alpha: number;
  df: number;
  n: number | null;
  power: number | null;
  critical_value: number | null;
  ncp: number | null;
  checks: AssumptionCheck[];
  summary: string;
}

export function computePowerChiSquare(
  projectId: number | string,
  params: PowerChiSquareParams,
): Promise<PowerChiSquareResult> {
  return apiFetch<PowerChiSquareResult>(`/api/projects/${projectId}/power/chi-square`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export type PowerAnovaParams = {
  groups: number;
  effect_size: number;
  alpha: number;
  n?: number | null;
  power?: number | null;
};

export interface PowerAnovaResult {
  solved_for: string;
  groups: number;
  effect_size: number;
  alpha: number;
  n: number | null;
  power: number | null;
  df_between: number | null;
  df_within: number | null;
  ncp: number | null;
  critical_value: number | null;
  checks: AssumptionCheck[];
  summary: string;
}

export function computePowerAnova(
  projectId: number | string,
  params: PowerAnovaParams,
): Promise<PowerAnovaResult> {
  return apiFetch<PowerAnovaResult>(`/api/projects/${projectId}/power/anova`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export type PowerCorrelationAlternative = "two_sided" | "less" | "greater";

export type PowerCorrelationParams = {
  effect_size: number;
  alternative?: PowerCorrelationAlternative;
  alpha: number;
  n?: number | null;
  power?: number | null;
};

export interface PowerCorrelationResult {
  solved_for: string;
  alternative: PowerCorrelationAlternative;
  alpha: number;
  effect_size: number;
  n: number | null;
  power: number | null;
  critical_value: number | null;
  checks: AssumptionCheck[];
  summary: string;
}

export function computePowerCorrelation(
  projectId: number | string,
  params: PowerCorrelationParams,
): Promise<PowerCorrelationResult> {
  return apiFetch<PowerCorrelationResult>(`/api/projects/${projectId}/power/correlation`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}

// Aliases for shorter names.

export interface NestedParams {
  alpha: number;
  confidence_level: number;
  adjustment: string;
  reml: boolean;
}

export interface NestedGroupOption {
  group_index: number;
  title: string;
  column_indices: number[];
}

export interface NestedGroupSummary {
  group_index: number;
  title: string;
  subcolumn_count: number;
  n: number;
  missing: number;
  non_numeric: number;
  mean: number | null;
  sd: number | null;
  median: number | null;
  subcolumn_spread: number | null;
  normality: NormalityTest;
  notes: string[];
}

export interface NestedSubcolumnSummary {
  group_index: number;
  group_title: string;
  column_index: number;
  title: string;
  n: number;
  mean: number | null;
  sd: number | null;
}

export interface NestedVarianceComponent {
  source: string;
  variance: number | null;
  sd: number | null;
}

export interface NestedFixedEffect {
  group_index: number;
  title: string;
  estimate: number | null;
  standard_error: number | null;
  df: number | null;
  statistic: number | null;
  p_value: number | null;
}

export interface NestedContrast {
  group_a_index: number;
  group_b_index: number;
  group_a_title: string;
  group_b_title: string;
  estimate: number | null;
  standard_error: number | null;
  df: number | null;
  statistic: number | null;
  p_value: number | null;
  p_adjusted: number | null;
  ci_lower: number | null;
  ci_upper: number | null;
  rejected: boolean | null;
}


export interface BartlettResult {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  note: string | null;
}

export interface NestedRows {
  total_rows: number;
  groups: number;
  subcolumns: number;
  observations: number;
  missing_cells: number;
  non_numeric_cells: number;
}

export interface NestedOmnibus {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  groups: number;
  subcolumns: number;
  observations: number;
  note: string | null;
}

export interface NestedLikelihoodRatio {
  available: boolean;
  statistic: number | null;
  df: number | null;
  p_value: number | null;
  log_likelihood_null: number | null;
  log_likelihood_full: number | null;
  note: string | null;
}

export interface NestedResidual {
  condition: string;
  fitted: number | null;
  residual: number | null;
  standardized_residual: number | null;
}

export interface NestedResult {
  table_id: number;
  table_name: string;
  kind: TableKind;
  params: NestedParams;
  groups: NestedGroupOption[];
  group_summaries: NestedGroupSummary[];
  subcolumns: NestedSubcolumnSummary[];
  rows: NestedRows;
  fixed_effects: NestedFixedEffect[];
  variance_components: NestedVarianceComponent[];
  subcolumn_variance: number | null;
  subcolumn_sd: number | null;
  residual_variance: number | null;
  residual_sd: number | null;
  residuals: NestedResidual[];
  residual_plot: FigurePayload | null;
  qq_plot: FigurePayload | null;
  residual_normality: NormalityTest;
  residual_homogeneity: BartlettResult;
  omnibus: NestedOmnibus;
  likelihood_ratio: NestedLikelihoodRatio;
  log_likelihood_null: number | null;
  log_likelihood_full: number | null;
  aic: number | null;
  bic: number | null;
  contrasts: NestedContrast[];
  checks: AssumptionCheck[];
  summary: string;
}

export function computeNested(
  tableId: number | string,
  params: NestedParams,
): Promise<NestedResult> {
  return runAnalysisJob<NestedResult>(tableId, "nested", params);
}
