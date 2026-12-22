import type {
  AssumptionCheck,
  OneWayAnovaResult,
  OneWayAnovaTest,
} from "../api/client";

const TEST_LABELS: Record<OneWayAnovaTest, string> = {
  ordinary: "Ordinary one-way ANOVA",
  welch: "Welch one-way ANOVA",
  brown_forsythe: "Brown-Forsythe one-way ANOVA",
};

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

function significance(value: boolean): string {
  return value ? "reject" : "do not reject";
}

export default function OneWayAnovaResultView({
  result,
}: {
  result: OneWayAnovaResult;
}) {
  const params = result.params;
  const omnibus = result.omnibus;
  const homogeneity = result.homogeneity;
  const rejected =
    omnibus.available &&
    omnibus.p_value !== null &&
    omnibus.p_value <= params.alpha;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: {TEST_LABELS[params.test]}, alpha {params.alpha}.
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
        <h3>Omnibus test</h3>
        {omnibus.available ? (
          <>
            <dl className="stat-grid">
              <div>
                <dt>Method</dt>
                <dd>{TEST_LABELS[omnibus.method]}</dd>
              </div>
              <div>
                <dt>F statistic</dt>
                <dd>{formatNumber(omnibus.statistic)}</dd>
              </div>
              <div>
                <dt>df1, df2</dt>
                <dd>
                  {formatNumber(omnibus.df1)}, {formatNumber(omnibus.df2)}
                </dd>
              </div>
              <div>
                <dt>p-value</dt>
                <dd>{formatP(omnibus.p_value)}</dd>
              </div>
              <div>
                <dt>Decision at alpha</dt>
                <dd>{significance(rejected)} the null of equal means</dd>
              </div>
              <div>
                <dt>SS between</dt>
                <dd>{formatNumber(omnibus.ss_between)}</dd>
              </div>
              <div>
                <dt>SS within</dt>
                <dd>{formatNumber(omnibus.ss_within)}</dd>
              </div>
              <div>
                <dt>SS total</dt>
                <dd>{formatNumber(omnibus.ss_total)}</dd>
              </div>
              <div>
                <dt>MS between</dt>
                <dd>{formatNumber(omnibus.ms_between)}</dd>
              </div>
              <div>
                <dt>MS within</dt>
                <dd>{formatNumber(omnibus.ms_within)}</dd>
              </div>
              <div>
                <dt>Eta squared</dt>
                <dd>{formatNumber(omnibus.eta_squared)}</dd>
              </div>
              <div>
                <dt>Omega squared</dt>
                <dd>{formatNumber(omnibus.omega_squared)}</dd>
              </div>
            </dl>
            {omnibus.note && <p className="muted">{omnibus.note}</p>}
          </>
        ) : (
          <p className="muted">
            Not available{omnibus.note ? `: ${omnibus.note}` : "."}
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
