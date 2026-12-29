import type {
  AssumptionCheck,
  NWayAnovaMeansResult,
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

function marginLabel(result: NWayAnovaMeansResult): string {
  return result.params.margins
    .map((margin) =>
      margin.map((position) => result.factors[position]?.column ?? `F${position + 1}`).join(" x "),
    )
    .join("; ");
}

export default function NAwayAnovaMeansResultView({
  result,
}: {
  result: NWayAnovaMeansResult;
}) {
  const factorColumns = result.factors.map((factor) => factor.column);

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: response {result.response_title}; factor order:{" "}
        {factorColumns.join(" → ") || "—"}; margins: {marginLabel(result) || "—"};
        confidence level: {confidencePercent(result.params.confidence_level)}; weights:{" "}
        {result.params.weights}. Rows used: {result.n_rows_used}; rows excluded:{" "}
        {result.n_rows_excluded}; residual df: {formatNumber(result.residual_df)}; residual MS:{" "}
        {formatNumber(result.residual_ms)}.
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
        <h3>Model-adjusted means</h3>
        <p className="muted">
          Proportional weights use the observed marginal frequencies of the factors not in
          each margin. Confidence intervals are plain {confidencePercent(result.params.confidence_level)}{" "}
          intervals, not adjusted for multiple comparisons.
        </p>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Margin</th>
                <th>Levels</th>
                <th>Adjusted mean</th>
                <th>SE</th>
                <th>df</th>
                <th>CI lower</th>
                <th>CI upper</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {result.means.map((mean, index) => (
                <tr key={`${mean.margin_index}-${mean.level_indices.join("-")}-${index}`}>
                  <td>{mean.source}</td>
                  <td>{mean.levels.join(" / ")}</td>
                  <td>{formatNumber(mean.estimate)}</td>
                  <td>{formatNumber(mean.standard_error)}</td>
                  <td>{formatNumber(mean.df)}</td>
                  <td>{formatNumber(mean.ci_lower)}</td>
                  <td>{formatNumber(mean.ci_upper)}</td>
                  <td>{mean.note ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AnalysisTableExportButton
          filenameStem={`${result.table_name}-n-way-anova-means`}
          columns={[
            "Margin",
            "Levels",
            "Adjusted mean",
            "SE",
            "df",
            "CI lower",
            "CI upper",
            "Note",
          ]}
          rows={result.means.map((mean) => [
            mean.source,
            mean.levels.join(" / "),
            mean.estimate,
            mean.standard_error,
            mean.df,
            mean.ci_lower,
            mean.ci_upper,
            mean.note ?? "",
          ])}
        />
      </div>
    </div>
  );
}
