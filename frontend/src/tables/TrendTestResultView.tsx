import type { AssumptionCheck, TrendTestResult } from "../api/client";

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

export default function TrendTestResultView({ result }: { result: TrendTestResult }) {
  const params = result.params;
  const anova = result.anova;
  const homogeneity = result.homogeneity;
  const trend = result.trend;
  const linearity = result.linearity;
  const confidencePercent = params.confidence_level * 100;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level{" "}
        {confidencePercent}%.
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
        <h3>Pooled ANOVA mean square</h3>
        {anova.available ? (
          <dl className="stat-grid">
            <div>
              <dt>MSE (within)</dt>
              <dd>{formatNumber(anova.mse)}</dd>
            </div>
            <div>
              <dt>df</dt>
              <dd>{formatNumber(anova.df)}</dd>
            </div>
            <div>
              <dt>Total N</dt>
              <dd>{anova.total_n}</dd>
            </div>
            <div>
              <dt>Groups</dt>
              <dd>{anova.num_groups}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available{anova.note ? `: ${anova.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Linear trend</h3>
        {trend.available ? (
          <dl className="stat-grid">
            <div>
              <dt>Slope per group step</dt>
              <dd>{formatNumber(trend.slope)}</dd>
            </div>
            <div>
              <dt>SE</dt>
              <dd>{formatNumber(trend.standard_error)}</dd>
            </div>
            <div>
              <dt>t</dt>
              <dd>{formatNumber(trend.t_statistic)}</dd>
            </div>
            <div>
              <dt>df</dt>
              <dd>{formatNumber(trend.df)}</dd>
            </div>
            <div>
              <dt>p-value</dt>
              <dd>{formatP(trend.p_value)}</dd>
            </div>
            <div>
              <dt>{confidencePercent}% CI</dt>
              <dd>
                [{formatNumber(trend.ci_lower)}, {formatNumber(trend.ci_upper)}]
              </dd>
            </div>
            <div>
              <dt>R squared</dt>
              <dd>{formatNumber(trend.r_squared)}</dd>
            </div>
            <div>
              <dt>Rejected at alpha</dt>
              <dd>{decisionLabel(trend.rejected)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available{trend.note ? `: ${trend.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Deviation from linearity</h3>
        {linearity.available ? (
          <dl className="stat-grid">
            <div>
              <dt>F</dt>
              <dd>{formatNumber(linearity.f_statistic)}</dd>
            </div>
            <div>
              <dt>df</dt>
              <dd>{formatNumber(linearity.df)}</dd>
            </div>
            <div>
              <dt>p-value</dt>
              <dd>{formatP(linearity.p_value)}</dd>
            </div>
            <div>
              <dt>Rejected at alpha</dt>
              <dd>{decisionLabel(linearity.rejected)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available{linearity.note ? `: ${linearity.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Homogeneity of variance (Bartlett&apos;s test)</h3>
        {homogeneity.available ? (
          <dl className="stat-grid">
            <div>
              <dt>Statistic</dt>
              <dd>{formatNumber(homogeneity.statistic)}</dd>
            </div>
            <div>
              <dt>df</dt>
              <dd>{formatNumber(homogeneity.df)}</dd>
            </div>
            <div>
              <dt>p-value</dt>
              <dd>{formatP(homogeneity.p_value)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available{homogeneity.note ? `: ${homogeneity.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Group summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Group</th>
                <th>Columns</th>
                <th>n</th>
                <th>Missing</th>
                <th>Non-numeric</th>
                <th>Mean</th>
                <th>SD</th>
                <th>Median</th>
                <th>Shapiro-Wilk p</th>
              </tr>
            </thead>
            <tbody>
              {result.group_summaries.map((group) => (
                <tr key={group.group_index}>
                  <td>{group.title}</td>
                  <td>{group.column_indices.map((index) => index + 1).join(", ")}</td>
                  <td>{group.n}</td>
                  <td>{group.missing}</td>
                  <td>{group.non_numeric}</td>
                  <td>{formatNumber(group.mean)}</td>
                  <td>{formatNumber(group.sd)}</td>
                  <td>{formatNumber(group.median)}</td>
                  <td>
                    {group.normality.available
                      ? formatP(group.normality.p_value)
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {result.group_summaries.some((group) => group.notes.length > 0) && (
          <ul className="descriptive-notes">
            {result.group_summaries.flatMap((group) =>
              group.notes.map((note, index) => (
                <li key={`${group.group_index}-${index}`}>
                  {group.title}: {note}
                </li>
              )),
            )}
          </ul>
        )}
      </div>
    </div>
  );
}
