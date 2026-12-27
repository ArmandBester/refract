import type { RocGroup, RocResult } from "../api/client";
import { checkStatusLabel, formatNumber } from "./nonlinearComparisonFormat";

function formatP(value: number | null): string {
  if (value === null) return "—";
  if (value !== 0 && Math.abs(value) < 0.0001) return value.toExponential(3);
  return formatNumber(value, 4);
}

function formatPercent(value: number): string {
  return `${Number((value * 100).toPrecision(6))}%`;
}

function formatThreshold(value: number | null): string {
  return value === null ? "±∞" : formatNumber(value);
}

function GroupSummary({ group, role }: { group: RocGroup; role: string }) {
  return (
    <section className="descriptive-column">
      <div className="row descriptive-column-header">
        <h3>
          {role}: {group.title}
        </h3>
        <span className="muted">
          columns {group.column_indices.map((index) => index + 1).join(", ")} · n ={" "}
          {group.n} · missing = {group.missing} · non-numeric = {group.non_numeric}
        </span>
      </div>
    </section>
  );
}

export default function RocResultView({ result }: { result: RocResult }) {
  const params = result.params;
  const confidence = formatPercent(params.confidence_level);

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: positive group &quot;{result.positive_group.title}&quot;,
        negative group &quot;{result.negative_group.title}&quot;, confidence level{" "}
        {confidence}, alpha {params.alpha}. Higher values indicate the positive
        group.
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

      <div className="descriptive-results">
        <GroupSummary group={result.negative_group} role="Negative group" />
        <GroupSummary group={result.positive_group} role="Positive group" />
      </div>

      <div>
        <h3>ROC curve results</h3>
        {result.available ? (
          <dl className="stat-grid">
            <div>
              <dt>AUC</dt>
              <dd>{formatNumber(result.auc)}</dd>
            </div>
            <div>
              <dt>DeLong standard error</dt>
              <dd>{formatNumber(result.standard_error)}</dd>
            </div>
            <div>
              <dt>{confidence} DeLong CI</dt>
              <dd>
                {result.ci_lower === null || result.ci_upper === null
                  ? "—"
                  : `${formatNumber(result.ci_lower)} to ${formatNumber(result.ci_upper)}`}
              </dd>
            </div>
            <div>
              <dt>z (AUC = 0.5)</dt>
              <dd>{formatNumber(result.z)}</dd>
            </div>
            <div>
              <dt>P value (AUC = 0.5)</dt>
              <dd>{formatP(result.p_value)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">ROC analysis is not available for these groups.</p>
        )}
        {result.notes.length > 0 && (
          <ul className="descriptive-notes">
            {result.notes.map((note, index) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        )}
      </div>

      {result.points.length > 0 && (
        <div>
          <h3>ROC curve points</h3>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Threshold</th>
                  <th>Sensitivity</th>
                  <th>Specificity</th>
                  <th>1 - specificity</th>
                </tr>
              </thead>
              <tbody>
                {result.points.map((point, index) => (
                  <tr key={index}>
                    <td>{formatThreshold(point.threshold)}</td>
                    <td>{formatNumber(point.sensitivity)}</td>
                    <td>{formatNumber(point.specificity)}</td>
                    <td>{formatNumber(1 - point.specificity)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
