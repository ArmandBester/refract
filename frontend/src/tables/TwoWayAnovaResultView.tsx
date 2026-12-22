import type {
  AssumptionCheck,
  TwoWayAnovaResult,
} from "../api/client";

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

export default function TwoWayAnovaResultView({
  result,
}: {
  result: TwoWayAnovaResult;
}) {
  return (
    <div className="descriptive-results">
      <p className="muted">Options used: alpha {result.params.alpha}.</p>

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
        <h3>Factor levels</h3>
        <dl className="stat-grid">
          <div>
            <dt>Factor A</dt>
            <dd>{result.factor_a_levels.join(", ")}</dd>
          </div>
          <div>
            <dt>Factor B</dt>
            <dd>{result.factor_b_levels.join(", ")}</dd>
          </div>
        </dl>
      </div>

      <div>
        <h3>ANOVA effects</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Source</th>
                <th>SS</th>
                <th>df</th>
                <th>MS</th>
                <th>F</th>
                <th>p-value</th>
                <th>Partial eta squared</th>
              </tr>
            </thead>
            <tbody>
              {result.effects.map((effect, index) => (
                <tr key={`${effect.source}-${index}`}>
                  <td>{effect.source}</td>
                  <td>{formatNumber(effect.ss)}</td>
                  <td>{formatNumber(effect.df)}</td>
                  <td>{formatNumber(effect.ms)}</td>
                  <td>{formatNumber(effect.statistic)}</td>
                  <td>{formatP(effect.p_value)}</td>
                  <td>{formatNumber(effect.partial_eta_squared)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3>Cell summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor A</th>
                <th>Factor B</th>
                <th>n</th>
                <th>Mean</th>
                <th>SD</th>
              </tr>
            </thead>
            <tbody>
              {result.cell_summaries.map((cell, index) => (
                <tr key={index}>
                  <td>{cell.factor_a_level}</td>
                  <td>{cell.factor_b_level}</td>
                  <td>{cell.n}</td>
                  <td>{formatNumber(cell.mean)}</td>
                  <td>{formatNumber(cell.sd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
