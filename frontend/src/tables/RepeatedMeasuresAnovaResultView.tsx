import type {
  AssumptionCheck,
  RepeatedMeasuresAnovaResult,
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

export default function RepeatedMeasuresAnovaResultView({
  result,
}: {
  result: RepeatedMeasuresAnovaResult;
}) {
  const params = result.params;
  const omnibus = result.omnibus;
  const sphericity = result.sphericity;
  const rejected =
    omnibus.available &&
    omnibus.p_value !== null &&
    omnibus.p_value <= params.alpha;
  const rows = result.rows;

  return (
    <div className="descriptive-results">
      <p className="muted">Options used: alpha {params.alpha}.</p>
      <p className="muted">
        Rows used: {rows.subjects_used} of {rows.total_rows} complete
        {rows.excluded_rows > 0
          ? ` (${rows.excluded_rows} excluded: ${rows.excluded_missing_cells} missing and ${rows.excluded_non_numeric_cells} non-numeric cell(s))`
          : ""}
        .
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
          <dl className="stat-grid">
            <div>
              <dt>F</dt>
              <dd>{formatNumber(omnibus.statistic)}</dd>
            </div>
            <div>
              <dt>df1</dt>
              <dd>{formatNumber(omnibus.df1)}</dd>
            </div>
            <div>
              <dt>df2</dt>
              <dd>{formatNumber(omnibus.df2)}</dd>
            </div>
            <div>
              <dt>p-value</dt>
              <dd>{formatP(omnibus.p_value)}</dd>
            </div>
            <div>
              <dt>Decision at alpha</dt>
              <dd>
                {rejected ? "reject" : "do not reject"} the null of no condition
                effect
              </dd>
            </div>
            <div>
              <dt>Subjects</dt>
              <dd>{omnibus.subjects}</dd>
            </div>
            <div>
              <dt>Conditions</dt>
              <dd>{omnibus.num_groups}</dd>
            </div>
            <div>
              <dt>Partial eta squared</dt>
              <dd>{formatNumber(omnibus.partial_eta_squared)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available{omnibus.note ? `: ${omnibus.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>ANOVA table</h3>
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
        <h3>Sphericity diagnostics</h3>
        {sphericity.available ? (
          <>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Test</th>
                    <th>Statistic / epsilon</th>
                    <th>df1</th>
                    <th>df2</th>
                    <th>p-value</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Mauchly&apos;s test</td>
                    <td>
                      {sphericity.mauchly_available
                        ? formatNumber(sphericity.mauchly_w)
                        : "not applicable"}
                    </td>
                    <td>{sphericity.mauchly_df ?? "—"}</td>
                    <td>—</td>
                    <td>
                      {sphericity.mauchly_available
                        ? formatP(sphericity.mauchly_p_value)
                        : "—"}
                    </td>
                  </tr>
                  <tr>
                    <td>Greenhouse-Geisser</td>
                    <td>{formatNumber(sphericity.greenhouse_geisser_epsilon)}</td>
                    <td>{formatNumber(sphericity.greenhouse_geisser_df1, 4)}</td>
                    <td>{formatNumber(sphericity.greenhouse_geisser_df2, 4)}</td>
                    <td>{formatP(sphericity.greenhouse_geisser_p_value)}</td>
                  </tr>
                  <tr>
                    <td>Huynh-Feldt</td>
                    <td>{formatNumber(sphericity.huynh_feldt_epsilon)}</td>
                    <td>{formatNumber(sphericity.huynh_feldt_df1, 4)}</td>
                    <td>{formatNumber(sphericity.huynh_feldt_df2, 4)}</td>
                    <td>{formatP(sphericity.huynh_feldt_p_value)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            {sphericity.note && <p className="muted">{sphericity.note}</p>}
          </>
        ) : (
          <p className="muted">
            Not available{sphericity.note ? `: ${sphericity.note}` : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Condition summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Condition</th>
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
