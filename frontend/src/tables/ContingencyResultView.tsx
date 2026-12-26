import type {
  AssumptionCheck,
  ContingencyResult,
  EffectEstimate,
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

function EffectBlock({ title, effect }: { title: string; effect: EffectEstimate }) {
  return (
    <div>
      <h3>{title}</h3>
      {effect.available ? (
        <>
          <dl className="stat-grid">
            <div>
              <dt>Estimate</dt>
              <dd>{formatNumber(effect.estimate)}</dd>
            </div>
            <div>
              <dt>CI lower</dt>
              <dd>{formatNumber(effect.ci_lower)}</dd>
            </div>
            <div>
              <dt>CI upper</dt>
              <dd>{formatNumber(effect.ci_upper)}</dd>
            </div>
            <div>
              <dt>CI method</dt>
              <dd>Woolf log</dd>
            </div>
          </dl>
          {effect.note && <p className="muted">{effect.note}</p>}
        </>
      ) : (
        <p className="muted">
          Not available{effect.note ? `: ${effect.note}` : "."}
        </p>
      )}
    </div>
  );
}

export default function ContingencyResultView({
  result,
}: {
  result: ContingencyResult;
}) {
  const params = result.params;
  const chi = result.chi_square;
  const fisher = result.fisher_exact;
  const rejected = chi.available && chi.p_value !== null && chi.p_value <= params.alpha;
  const confidencePercent = formatNumber(params.confidence_level * 100, 4);

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, Yates correction{" "}
        {params.yates_correction ? "on" : "off"}, confidence level{" "}
        {params.confidence_level}.
      </p>

      <div>
        <h3>Counts</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Row</th>
                {result.column_labels.map((label, index) => (
                  <th key={index}>{label}</th>
                ))}
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {result.row_labels.map((label, rowIndex) => (
                <tr key={rowIndex}>
                  <td>{label}</td>
                  {result.counts[rowIndex].map((count, columnIndex) => (
                    <td key={columnIndex}>{count}</td>
                  ))}
                  <td>{result.row_totals[rowIndex]}</td>
                </tr>
              ))}
              <tr>
                <td>
                  <strong>Total</strong>
                </td>
                {result.column_totals.map((total, index) => (
                  <td key={index}>
                    <strong>{total}</strong>
                  </td>
                ))}
                <td>
                  <strong>{result.grand_total}</strong>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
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
        <h3>Chi-square test</h3>
        {chi.available ? (
          <>
            <dl className="stat-grid">
              <div>
                <dt>Statistic</dt>
                <dd>{formatNumber(chi.statistic)}</dd>
              </div>
              <div>
                <dt>df</dt>
                <dd>{formatNumber(chi.df)}</dd>
              </div>
              <div>
                <dt>p-value</dt>
                <dd>{formatP(chi.p_value)}</dd>
              </div>
              <div>
                <dt>Yates correction</dt>
                <dd>{chi.yates_correction ? "yes" : "no"}</dd>
              </div>
              <div>
                <dt>Decision at alpha</dt>
                <dd>{rejected ? "reject" : "do not reject"} independence</dd>
              </div>
            </dl>
            {chi.note && <p className="muted">{chi.note}</p>}
          </>
        ) : (
          <p className="muted">
            Not available{chi.note ? `: ${chi.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Fisher exact test (two-sided)</h3>
        {fisher.available ? (
          <dl className="stat-grid">
            <div>
              <dt>p-value</dt>
              <dd>{formatP(fisher.p_value)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available{fisher.note ? `: ${fisher.note}` : "."}
          </p>
        )}
      </div>

      <p className="muted">Confidence interval level: {confidencePercent}%.</p>
      <EffectBlock title="Odds ratio" effect={result.odds_ratio} />
      <EffectBlock title="Relative risk" effect={result.relative_risk} />

      <div>
        <h3>Expected counts</h3>
        {result.expected ? (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Row</th>
                  {result.column_labels.map((label, index) => (
                    <th key={index}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.expected.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    <td>{result.row_labels[rowIndex]}</td>
                    {row.map((value, columnIndex) => (
                      <td key={columnIndex}>{formatNumber(value, 4)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">
            Not available because a row or column total is zero.
          </p>
        )}
      </div>
    </div>
  );
}
