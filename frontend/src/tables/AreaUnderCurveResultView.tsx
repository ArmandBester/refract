import type { AreaUnderCurveResult } from "../api/client";
import { checkStatusLabel, formatNumber } from "./nonlinearComparisonFormat";

export default function AreaUnderCurveResultView({
  result,
}: {
  result: AreaUnderCurveResult;
}) {
  const params = result.params;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: baseline {formatNumber(params.baseline)}; X range{" "}
        {params.x_from === null ? "start" : formatNumber(params.x_from)} to{" "}
        {params.x_to === null ? "end" : formatNumber(params.x_to)}
        {params.bootstrap_replicates > 0
          ? `; bootstrap ${params.bootstrap_replicates} replicates, seed ${params.bootstrap_seed}, confidence ${formatNumber(params.confidence_level)}`
          : ""}.
      </p>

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
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
      </div>

      <div>
        <h3>Area under the curve</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Y column</th>
                <th>n</th>
                <th>Missing</th>
                <th>Non-numeric</th>
                <th>AUC</th>
                <th>Normalized AUC</th>
                <th>AUC CI lower</th>
                <th>AUC CI upper</th>
                <th>p-value</th>
              </tr>
            </thead>
            <tbody>
              {result.y_results.map((entry) => (
                <tr key={entry.column_index}>
                  <td>{entry.title}</td>
                  <td>{entry.n_pairs}</td>
                  <td>{entry.missing_pairs}</td>
                  <td>{entry.non_numeric_pairs}</td>
                  <td>{formatNumber(entry.auc)}</td>
                  <td>{entry.normalized_auc === null ? "—" : formatNumber(entry.normalized_auc)}</td>
                  <td>{entry.auc_ci_lower === null ? "—" : formatNumber(entry.auc_ci_lower)}</td>
                  <td>{entry.auc_ci_upper === null ? "—" : formatNumber(entry.auc_ci_upper)}</td>
                  <td>{entry.auc_p_value === null ? "—" : formatNumber(entry.auc_p_value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted">X column: {result.x_column_title}</p>
      </div>
    </div>
  );
}