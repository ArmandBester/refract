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

export type TableKind = "column" | "xy" | "grouped";
export type ColumnRole = "x" | "y" | "value";
export type DelimiterChoice = "auto" | "," | "\t" | ";";

export interface ColumnSpec {
  title: string;
  role: ColumnRole;
  group: string | null;
}

export interface TableSummary {
  id: number;
  project_id: number;
  name: string;
  kind: TableKind;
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

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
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
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep the default message.
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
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

export function listTables(projectId: number | string): Promise<TableSummary[]> {
  return apiFetch<TableSummary[]>(`/api/projects/${projectId}/tables`);
}

export function createTable(
  projectId: number,
  name: string,
  kind: TableKind,
): Promise<TableData> {
  return apiFetch<TableData>(`/api/projects/${projectId}/tables`, {
    method: "POST",
    body: JSON.stringify({ name, kind }),
  });
}

export function importTable(
  projectId: number,
  payload: {
    name: string;
    kind: TableKind;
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

export function getTable(id: number | string): Promise<TableData> {
  return apiFetch<TableData>(`/api/tables/${id}`);
}

export function updateTable(
  id: number,
  payload: { name?: string; columns?: ColumnSpec[]; rows?: (string | null)[][] },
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
  return apiFetch<DescriptiveResult>(`/api/tables/${tableId}/analyses/descriptive`, {
    method: "POST",
    body: JSON.stringify(params),
  });
}
