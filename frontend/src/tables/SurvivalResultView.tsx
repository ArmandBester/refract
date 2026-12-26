import type { ReactNode } from "react";

import type { SurvivalResult } from "../api/client";
import { checkStatusLabel, formatNumber, formatP } from "./nonlinearComparisonFormat";

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export default function SurvivalResultView({ result }: { result: SurvivalResult }) {
  const params = result.params;
  const logRank = result.log_rank;
  const trend = result.log_rank_trend;
  const rows = result.rows;
  const rejected =
    logRank.available && logRank.p_value !== null && logRank.p_value <= params.alpha;
  const trendRejected =
    trend.available && trend.p_value !== null && trend.p_value <= params.alpha;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {params.confidence_level}.
      </p>

      <div>
        <h3>Data summary</h3>
        <dl className="stat-grid">
          <Stat label="Subjects">{rows.subjects}</Stat>
          <Stat label="Groups">{rows.groups}</Stat>
          <Stat label="Events">{rows.events}</Stat>
          <Stat label="Censored">{rows.censored}</Stat>
          <Stat label="Missing rows">{rows.missing_rows}</Stat>
          <Stat label="Zero-time rows excluded">{rows.zero_time_rows}</Stat>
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
              <Stat label="Statistic">{formatNumber(logRank.statistic)}</Stat>
              <Stat label="df">{formatNumber(logRank.df)}</Stat>
              <Stat label="p-value">{formatP(logRank.p_value)}</Stat>
              <Stat label="Decision at alpha">
                {rejected ? "reject equal survival" : "do not reject equal survival"}
              </Stat>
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
          <p className="muted">Not available{logRank.note ? `: ${logRank.note}` : "."}</p>
        )}
      </div>

      <div>
        <h3>Log-rank trend test</h3>
        {trend.available ? (
          <>
            <dl className="stat-grid">
              <Stat label="Statistic">{formatNumber(trend.statistic)}</Stat>
              <Stat label="df">{formatNumber(trend.df)}</Stat>
              <Stat label="p-value">{formatP(trend.p_value)}</Stat>
              <Stat label="Decision at alpha">
                {trendRejected ? "reject no trend" : "do not reject no trend"}
              </Stat>
            </dl>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Group</th>
                    <th>Score</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(trend.scores).map(([group, score]) => (
                    <tr key={group}>
                      <td>{group}</td>
                      <td>{formatNumber(score)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p className="muted">Not available{trend.note ? `: ${trend.note}` : "."}</p>
        )}
      </div>

      {result.curves.map((curve) => (
        <div key={curve.group}>
          <h3>Kaplan-Meier curve: {curve.group}</h3>
          <dl className="stat-grid">
            <Stat label="Subjects">{curve.subjects}</Stat>
            <Stat label="Events">{curve.events}</Stat>
            <Stat label="Censored">{curve.censored}</Stat>
            <Stat label="Median survival">{formatNumber(curve.median_survival)}</Stat>
            <Stat label="Median CI lower">{formatNumber(curve.median_ci_lower)}</Stat>
            <Stat label="Median CI upper">{formatNumber(curve.median_ci_upper)}</Stat>
            <Stat label="RMST">{formatNumber(curve.rmst)}</Stat>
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
