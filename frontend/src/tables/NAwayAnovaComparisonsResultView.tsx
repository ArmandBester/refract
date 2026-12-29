import type {
  AssumptionCheck,
  NWayAnovaComparison,
  NWayAnovaComparisonsResult,
} from "../api/client";
import AnalysisTableExportButton from "./AnalysisTableExportButton";

function formatNumber(value: number | null | undefined, digits = 6): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  return Number(value.toPrecision(digits)).toString();
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function confidencePercent(level: number): string {
  return `${Number((level * 100).toPrecision(6))}%`;
}

function requestLabel(comparison: NWayAnovaComparison): string {
  return comparison.by_source
    ? `${comparison.source} within ${comparison.by_source}`
    : comparison.source;
}

function contrastLabel(comparison: NWayAnovaComparison): string {
  return `${comparison.margin_levels_a.join(" / ")} - ${comparison.margin_levels_b.join(" / ")}`;
}

function requestOptions(result: NWayAnovaComparisonsResult): string {
  return result.params.requests
    .map((request) => {
      const margin = request.margin
        .map((position) => result.factors[position]?.column ?? `F${position + 1}`)
        .join(" x ");
      if (request.by.length === 0) return margin;
      const by = request.by
        .map((position) => result.factors[position]?.column ?? `F${position + 1}`)
        .join(" x ");
      return `${margin} within ${by}`;
    })
    .join("; ");
}

export default function NAwayAnovaComparisonsResultView({
  result,
}: {
  result: NWayAnovaComparisonsResult;
}) {
  const factorColumns = result.factors.map((factor) => factor.column);

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: response {result.response_title}; factor order:{" "}
        {factorColumns.join(" → ") || "—"}; requests: {requestOptions(result) || "—"};
        confidence level: {confidencePercent(result.params.confidence_level)}; weights:{" "}
        {result.params.weights}; adjustment: {result.params.adjustment}. Rows used:{" "}
        {result.n_rows_used}; rows excluded: {result.n_rows_excluded}; residual df:{" "}
        {formatNumber(result.residual_df)}; residual MS: {formatNumber(result.residual_ms)}.
        Comparisons: {result.adjustment.available_comparisons} available,{" "}
        {result.adjustment.unavailable_comparisons} unavailable,{" "}
        {result.adjustment.family_count} adjustment families, largest family{" "}
        {result.adjustment.max_family_size}.
      </p>

      <div>
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
      </div>

      <div>
        <h3>Assumption checks</h3>
        <ul className="check-list">
          {result.checks.map((check) => (
            <li key={check.name} className={`check-item check-${check.status}`}>
              <span className="check-badge">{checkStatusLabel(check.status)}</span>
              <span>
                <strong>{check.name}:</strong> {check.detail}
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div>
        <h3>Pairwise and simple-effect comparisons</h3>
        <p className="muted">
          Differences are first adjusted level minus second adjusted level. Holm adjusted
          p-values use each by group as a separate family over available comparisons.
          Confidence intervals are plain{" "}
          {confidencePercent(result.params.confidence_level)} intervals, not adjusted for
          multiple comparisons.
        </p>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Request</th>
                <th>By group</th>
                <th>Comparison</th>
                <th>Difference</th>
                <th>SE</th>
                <th>df</th>
                <th>t</th>
                <th>Raw p</th>
                <th>Holm p</th>
                <th>CI lower</th>
                <th>CI upper</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {result.comparisons.map((comparison) => (
                <tr key={comparison.comparison_index}>
                  <td>{requestLabel(comparison)}</td>
                  <td>{comparison.by_levels.join(" / ") || "—"}</td>
                  <td>{contrastLabel(comparison)}</td>
                  <td>{formatNumber(comparison.estimate)}</td>
                  <td>{formatNumber(comparison.standard_error)}</td>
                  <td>{formatNumber(comparison.df)}</td>
                  <td>{formatNumber(comparison.t_statistic)}</td>
                  <td>{formatNumber(comparison.p_value)}</td>
                  <td>{formatNumber(comparison.p_value_adjusted)}</td>
                  <td>{formatNumber(comparison.ci_lower)}</td>
                  <td>{formatNumber(comparison.ci_upper)}</td>
                  <td>{comparison.note ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AnalysisTableExportButton
          filenameStem={`${result.table_name}-n-way-anova-comparisons`}
          columns={[
            "Request",
            "By group",
            "Comparison",
            "Difference",
            "SE",
            "df",
            "t",
            "Raw p",
            "Holm p",
            "CI lower",
            "CI upper",
            "Note",
          ]}
          rows={result.comparisons.map((comparison) => [
            requestLabel(comparison),
            comparison.by_levels.join(" / "),
            contrastLabel(comparison),
            comparison.estimate,
            comparison.standard_error,
            comparison.df,
            comparison.t_statistic,
            comparison.p_value,
            comparison.p_value_adjusted,
            comparison.ci_lower,
            comparison.ci_upper,
            comparison.note ?? "",
          ])}
        />
      </div>
    </div>
  );
}
