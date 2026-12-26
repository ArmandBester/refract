import type { SurvivalResult } from "../api/client";
import { checkStatusLabel, formatNumber, formatP } from "./nonlinearComparisonFormat";

export default function SurvivalResultView({ result }: { result: SurvivalResult }) {
  const params = result.params;
  const logRank = result.log_rank;
  const rows = result.rows;
  const rejected =
    logRank.available && logRank.p_value !== null && logRank.p_value <= params.alpha;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {params.confidence_level}.
      </p>

      <div>
        <h3>Data summary</h3>
        <dl className="stat-grid">
          <div>
            <dt>Subjects</dt>
            <dd>{rows.subjects}</dd>
          </div>
          <div>
            <dt>Groups</dt>
            <dd>{rows.groups}</dd>
          </div>
          <div>
            <dt>Events</dt>
            <dd>{rows.events}</dd>
          </div>
          <div>
            <dt>Censored</dt>
            <dd>{rows.censored}</dd>
          </div>
          <div>
            <dt>Missing rows</dt>
            <dd>{rows.missing_rows}</dd>
          </div>
          <div>
            <dt>Zero-time rows excluded</dt>
            <dd>{rows.zero_time_rows}</dd>
          </div>
        </dl>
        {result.notes.length > 0 && (
          <ul className="muted">
            {result.notes.map((note, index) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        )}
      </div>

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
        <h3>Log-rank test</h3>
        {logRank.available ? (
          <>
            <dl className="stat-grid">
              <div>
                <dt>Statistic</dt>
                <dd>{formatNumber(logRank.statistic)}</dd>
              </div>
              <div>
                <dt>df</dt>
                <dd>{formatNumber(logRank.df)}</dd>
              </div>
              <div>
                <dt>p-value</dt>
                <dd>{formatP(logRank.p_value)}</dd>
              </div>
              <div>
                <dt>Decision at alpha</dt>
                <dd>{rejected ? "reject equal survival" : "do not reject equal survival"}</dd>
              </div>
            </dl>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Group</th>
                    <th>Subjects</th>
                    <th>Observed events</th>
                    <th>Expected events</th>
                  </tr>
                </thead>
                <tbody>
                  {logRank.groups.map((group) => (
                    <tr key={group.group}>
                      <td>{group.group}</td>
                      <td>{group.subjects}</td>
                      <td>{group.events}</td>
                      <td>{formatNumber(group.expected_events, 4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p className="muted">
            Not available{logRank.note ? `: ${logRank.note}` : "."}
          </p>
        )}
      </div>

      {result.curves.map((curve) => (
        <div key={curve.group}>
          <h3>Kaplan-Meier curve: {curve.group}</h3>
          <dl className="stat-grid">
            <div>
              <dt>Subjects</dt>
              <dd>{curve.subjects}</dd>
            </div>
            <div>
              <dt>Events</dt>
              <dd>{curve.events}</dd>
            </div>
            <div>
              <dt>Censored</dt>
              <dd>{curve.censored}</dd>
            </div>
            <div>
              <dt>Median survival</dt>
              <dd>{formatNumber(curve.median_survival)}</dd>
            </div>
            <div>
              <dt>Median CI lower</dt>
              <dd>{formatNumber(curve.median_ci_lower)}</dd>
            </div>
            <div>
              <dt>Median CI upper</dt>
              <dd>{formatNumber(curve.median_ci_upper)}</dd>
            </div>
            <div>
              <dt>RMST</dt>
              <dd>{formatNumber(curve.rmst)}</dd>
            </div>
          </dl>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>At risk</th>
                  <th>Events</th>
                  <th>Censored</th>
                  <th>Survival</th>
                  <th>SE</th>
                  <th>CI lower</th>
                  <th>CI upper</th>
                </tr>
              </thead>
              <tbody>
                {curve.points.map((point) => (
                  <tr key={point.time}>
                    <td>{formatNumber(point.time)}</td>
                    <td>{point.n_at_risk}</td>
                    <td>{point.events}</td>
                    <td>{point.censored}</td>
                    <td>{formatNumber(point.survival, 4)}</td>
                    <td>{formatNumber(point.standard_error, 4)}</td>
                    <td>{formatNumber(point.ci_lower, 4)}</td>
                    <td>{formatNumber(point.ci_upper, 4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </div>
  );
}
