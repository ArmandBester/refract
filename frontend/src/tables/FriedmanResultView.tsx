import type { AssumptionCheck, FriedmanResult } from "../api/client";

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

export default function FriedmanResultView({
  result,
}: {
  result: FriedmanResult;
}) {
  const params = result.params;
  const omnibus = result.omnibus;
  const rejected =
    omnibus.available &&
    omnibus.p_value !== null &&
    omnibus.p_value <= params.alpha;

  return (
    <div className="descriptive-results">
      <p className="muted">Options used: alpha {params.alpha}.</p>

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
                <dt>Chi-squared</dt>
                <dd>{formatNumber(omnibus.statistic)}</dd>
              </div>
              <div>
                <dt>df</dt>
                <dd>{formatNumber(omnibus.df)}</dd>
              </div>
              <div>
                <dt>p-value</dt>
                <dd>{formatP(omnibus.p_value)}</dd>
              </div>
              <div>
                <dt>Decision at alpha</dt>
                <dd>
                  {rejected ? "reject" : "do not reject"} the null of no
                  treatment effect
                </dd>
              </div>
              <div>
                <dt>Complete blocks</dt>
                <dd>{omnibus.total_blocks}</dd>
              </div>
              <div>
                <dt>Treatments</dt>
                <dd>{omnibus.num_groups}</dd>
              </div>
              <div>
                <dt>Ties present</dt>
                <dd>{omnibus.ties_present ? "yes" : "no"}</dd>
              </div>
              <div>
                <dt>Tie correction</dt>
                <dd>{formatNumber(omnibus.tie_correction)}</dd>
              </div>
              <div>
                <dt>Kendall&apos;s W</dt>
                <dd>{formatNumber(omnibus.kendall_w)}</dd>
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
        <h3>Treatment summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Treatment</th>
                <th>Column</th>
                <th>n</th>
                <th>Missing</th>
                <th>Non-numeric</th>
                <th>Mean</th>
                <th>SD</th>
                <th>Median</th>
                <th>Q1</th>
                <th>Q3</th>
                <th>IQR</th>
                <th>Mean rank</th>
                <th>Rank sum</th>
                <th>Shapiro-Wilk p</th>
              </tr>
            </thead>
            <tbody>
              {result.group_summaries.map((group) => (
                <tr key={group.group_index}>
                  <td>{group.title}</td>
                  <td>{group.column_index + 1}</td>
                  <td>{group.n}</td>
                  <td>{group.missing}</td>
                  <td>{group.non_numeric}</td>
                  <td>{formatNumber(group.mean)}</td>
                  <td>{formatNumber(group.sd)}</td>
                  <td>{formatNumber(group.median)}</td>
                  <td>{formatNumber(group.q1)}</td>
                  <td>{formatNumber(group.q3)}</td>
                  <td>{formatNumber(group.iqr)}</td>
                  <td>{formatNumber(group.mean_rank)}</td>
                  <td>{formatNumber(group.rank_sum)}</td>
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

      <div>
        <h3>Block summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Block row</th>
                <th>Ranks</th>
                <th>Tied within block</th>
              </tr>
            </thead>
            <tbody>
              {result.block_summaries.map((block) => (
                <tr key={block.row_index}>
                  <td>{block.row_index + 1}</td>
                  <td>{block.ranks.map((rank) => formatNumber(rank, 4)).join(", ")}</td>
                  <td>{block.tied ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
