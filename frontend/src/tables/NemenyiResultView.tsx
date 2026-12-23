import type { AssumptionCheck, NemenyiResult } from "../api/client";

function formatNumber(value: number | null | undefined, digits = 6): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  return Number(value.toPrecision(digits)).toString();
}

function formatP(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  if (value !== 0 && Math.abs(value) < 0.0001) return value.toExponential(3);
  return formatNumber(value, 4);
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function decisionLabel(value: boolean | null): string {
  if (value === null) return "—";
  return value ? "yes" : "no";
}

export default function NemenyiResultView({
  result,
}: {
  result: NemenyiResult;
}) {
  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {result.params.alpha}, confidence level{" "}
        {result.params.confidence_level * 100}%.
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
        <h3>Comparison settings</h3>
        <dl className="stat-grid">
          <div>
            <dt>Pairwise comparisons</dt>
            <dd>{result.comparisons.length}</dd>
          </div>
          <div>
            <dt>Complete blocks</dt>
            <dd>{result.blocks.blocks_used}</dd>
          </div>
          <div>
            <dt>Total N</dt>
            <dd>{result.total_n}</dd>
          </div>
          <div>
            <dt>Ties present</dt>
            <dd>{result.ties_present ? "yes" : "no"}</dd>
          </div>
        </dl>
      </div>

      <div>
        <h3>Pairwise comparisons</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Group A</th>
                <th>Group B</th>
                <th>Mean rank difference</th>
                <th>{result.params.confidence_level * 100}% simultaneous CI lower</th>
                <th>{result.params.confidence_level * 100}% simultaneous CI upper</th>
                <th>q</th>
                <th>p-value</th>
                <th>Rejected</th>
              </tr>
            </thead>
            <tbody>
              {result.comparisons.map((comparison) => (
                <tr key={comparison.comparison_index}>
                  <td>{comparison.group_a_title}</td>
                  <td>{comparison.group_b_title}</td>
                  <td>{formatNumber(comparison.mean_rank_difference)}</td>
                  <td>{formatNumber(comparison.ci_lower)}</td>
                  <td>{formatNumber(comparison.ci_upper)}</td>
                  <td>{formatNumber(comparison.q_statistic)}</td>
                  <td>{formatP(comparison.p_value)}</td>
                  <td>{decisionLabel(comparison.rejected)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {result.comparisons.some((comparison) => !comparison.available) && (
          <ul className="descriptive-notes">
            {result.comparisons
              .filter((comparison) => !comparison.available)
              .map((comparison) => (
                <li key={comparison.comparison_index}>
                  {comparison.group_a_title} vs {comparison.group_b_title}:{" "}
                  {comparison.note ?? "Unavailable."}
                </li>
              ))}
          </ul>
        )}
      </div>

      <div>
        <h3>Group summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Group</th>
                <th>n</th>
                <th>Missing</th>
                <th>Non-numeric</th>
                <th>Mean</th>
                <th>SD</th>
                <th>Median</th>
                <th>Mean rank</th>
                <th>Rank sum</th>
              </tr>
            </thead>
            <tbody>
              {result.group_summaries.map((group) => (
                <tr key={group.group_index}>
                  <td>{group.title}</td>
                  <td>{group.n}</td>
                  <td>{group.missing}</td>
                  <td>{group.non_numeric}</td>
                  <td>{formatNumber(group.mean)}</td>
                  <td>{formatNumber(group.sd)}</td>
                  <td>{formatNumber(group.median)}</td>
                  <td>{formatNumber(group.mean_rank)}</td>
                  <td>{formatNumber(group.rank_sum)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
