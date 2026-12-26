import type { ReactNode } from "react";

import type { CoxResult } from "../api/client";
import { checkStatusLabel, formatNumber, formatP } from "./nonlinearComparisonFormat";

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export default function CoxResultView({ result }: { result: CoxResult }) {
  const params = result.params;
  const ph = result.ph_test;
  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {params.confidence_level}, ties{" "}
        {params.ties}.
      </p>

      <div>
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
      </div>

      <div>
        <h3>Data summary</h3>
        <dl className="stat-grid">
          <Stat label="Subjects used">{result.n_subjects}</Stat>
          <Stat label="Events">{result.n_events}</Stat>
          <Stat label="Rows excluded">{result.n_excluded}</Stat>
          <Stat label="Log-likelihood">{formatNumber(result.log_likelihood)}</Stat>
          <Stat label="Null log-likelihood">{formatNumber(result.null_log_likelihood)}</Stat>
          <Stat label="AIC">{formatNumber(result.aic)}</Stat>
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

      {!result.available ? (
        <p className="muted">Not available{result.note ? `: ${result.note}` : "."}</p>
      ) : (
        <>
          <div>
            <h3>Overall test</h3>
            <dl className="stat-grid">
              <Stat label="Likelihood-ratio chi-square">
                {formatNumber(result.overall.statistic)}
              </Stat>
              <Stat label="df">{formatNumber(result.overall.df)}</Stat>
              <Stat label="p-value">{formatP(result.overall.p_value)}</Stat>
            </dl>
          </div>

          <div>
            <h3>Predictors</h3>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Column</th>
                    <th>Role</th>
                    <th>Coding</th>
                    <th>Levels</th>
                    <th>Reference</th>
                  </tr>
                </thead>
                <tbody>
                  {result.predictors.map((predictor, index) => (
                    <tr key={`${predictor.column}-${index}`}>
                      <td>{predictor.column}</td>
                      <td>{predictor.role}</td>
                      <td>{predictor.coding}</td>
                      <td>{predictor.levels.length > 0 ? predictor.levels.join(", ") : "—"}</td>
                      <td>{predictor.reference_level ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h3>Coefficients</h3>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Term</th>
                    <th>Coefficient</th>
                    <th>SE</th>
                    <th>z</th>
                    <th>p-value</th>
                    <th>Hazard ratio</th>
                    <th>CI lower</th>
                    <th>CI upper</th>
                  </tr>
                </thead>
                <tbody>
                  {result.coefficients.map((coefficient) => (
                    <tr key={coefficient.term}>
                      <td>{coefficient.term}</td>
                      <td>{formatNumber(coefficient.coefficient)}</td>
                      <td>{formatNumber(coefficient.standard_error)}</td>
                      <td>{formatNumber(coefficient.z)}</td>
                      <td>{formatP(coefficient.p_value)}</td>
                      <td>{formatNumber(coefficient.hazard_ratio)}</td>
                      <td>{formatNumber(coefficient.ci_lower)}</td>
                      <td>{formatNumber(coefficient.ci_upper)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h3>Proportional-hazards test</h3>
            {ph.available ? (
              <>
                <dl className="stat-grid">
                  <Stat label="Global chi-square">{formatNumber(ph.global_statistic)}</Stat>
                  <Stat label="df">{formatNumber(ph.global_df)}</Stat>
                  <Stat label="p-value">{formatP(ph.global_p_value)}</Stat>
                </dl>
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Term</th>
                        <th>Chi-square</th>
                        <th>df</th>
                        <th>p-value</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ph.terms.map((term) => (
                        <tr key={term.term}>
                          <td>{term.term}</td>
                          <td>{formatNumber(term.statistic)}</td>
                          <td>{formatNumber(term.df)}</td>
                          <td>{formatP(term.p_value)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <p className="muted">Not available{ph.note ? `: ${ph.note}` : "."}</p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
