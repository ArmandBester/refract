import type {
  AssumptionCheck,
  RepeatedMeasuresTwoWayAnovaResult,
  RepeatedMeasuresTwoWayAnovaSphericityCorrection,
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

function CorrectionRows({
  label,
  correction,
}: {
  label: string;
  correction: RepeatedMeasuresTwoWayAnovaSphericityCorrection;
}) {
  return (
    <tr>
      <td>{label}</td>
      <td>{formatNumber(correction.epsilon)}</td>
      <td>{formatNumber(correction.factor_b_df1, 4)}</td>
      <td>{formatNumber(correction.df2, 4)}</td>
      <td>{formatP(correction.factor_b_p_value)}</td>
      <td>{formatNumber(correction.interaction_df1, 4)}</td>
      <td>{formatP(correction.interaction_p_value)}</td>
    </tr>
  );
}

export default function RepeatedMeasuresTwoWayAnovaResultView({
  result,
}: {
  result: RepeatedMeasuresTwoWayAnovaResult;
}) {
  const params = result.params;
  const sphericity = result.sphericity;
  const rows = result.rows;
  const effectNotes = result.effects.filter((effect) => effect.note !== null);
  const cellNotes = result.cell_summaries.flatMap((cell) =>
    cell.notes.map((note, index) => ({
      key: `${cell.factor_a_index}-${cell.factor_b_index}-${index}`,
      label: `${cell.factor_a_level} / ${cell.factor_b_level}`,
      note,
    })),
  );
  return (
    <div className="descriptive-results">
      <p className="muted">Options used: alpha {params.alpha}.</p>
      <p className="muted">
        Subjects used: {rows.subjects_used} complete across {rows.groups.length} Factor A
        group(s) ({rows.total_rows} table row(s) checked per group
        {rows.excluded_rows > 0
          ? `; ${rows.excluded_rows} subject row(s) excluded across groups: ${rows.excluded_missing_cells} missing and ${rows.excluded_non_numeric_cells} non-numeric cell(s)`
          : ""}
        ).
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
        <h3>Factor levels</h3>
        <dl className="stat-grid">
          <div>
            <dt>Factor A (between subjects)</dt>
            <dd>{result.factor_a_levels.join(", ")}</dd>
          </div>
          <div>
            <dt>Factor B (within subjects)</dt>
            <dd>{result.factor_b_levels.join(", ")}</dd>
          </div>
        </dl>
      </div>

      <div>
        <h3>ANOVA table</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Source</th>
                <th>Stratum</th>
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
                  <td>{effect.stratum}</td>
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
        {effectNotes.length > 0 && (
          <ul className="descriptive-notes">
            {effectNotes.map((effect, index) => (
              <li key={`${effect.source}-note-${index}`}>
                {effect.source}: {effect.note}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3>Sphericity diagnostics (Factor B)</h3>
        {sphericity.available ? (
          <>
            {sphericity.mauchly_available ? (
              <dl className="stat-grid">
                <div>
                  <dt>Mauchly&apos;s W</dt>
                  <dd>{formatNumber(sphericity.mauchly_w)}</dd>
                </div>
                <div>
                  <dt>Mauchly df</dt>
                  <dd>{formatNumber(sphericity.mauchly_df)}</dd>
                </div>
                <div>
                  <dt>Mauchly p-value</dt>
                  <dd>{formatP(sphericity.mauchly_p_value)}</dd>
                </div>
              </dl>
            ) : (
              <p className="muted">Mauchly&apos;s test: not applicable.</p>
            )}
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Correction</th>
                    <th>Epsilon</th>
                    <th>Factor B df1</th>
                    <th>df2</th>
                    <th>Factor B p-value</th>
                    <th>A x B df1</th>
                    <th>A x B p-value</th>
                  </tr>
                </thead>
                <tbody>
                  <CorrectionRows
                    label="Greenhouse-Geisser"
                    correction={sphericity.greenhouse_geisser}
                  />
                  <CorrectionRows label="Huynh-Feldt" correction={sphericity.huynh_feldt} />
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
        <h3>Cell summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor A</th>
                <th>Factor B</th>
                <th>Subjects</th>
                <th>Missing</th>
                <th>Non-numeric</th>
                <th>Mean</th>
                <th>SD</th>
              </tr>
            </thead>
            <tbody>
              {result.cell_summaries.map((cell) => (
                <tr key={`${cell.factor_a_index}-${cell.factor_b_index}`}>
                  <td>{cell.factor_a_level}</td>
                  <td>{cell.factor_b_level}</td>
                  <td>{cell.n}</td>
                  <td>{cell.missing}</td>
                  <td>{cell.non_numeric}</td>
                  <td>{formatNumber(cell.mean)}</td>
                  <td>{formatNumber(cell.sd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {cellNotes.length > 0 && (
          <ul className="descriptive-notes">
            {cellNotes.map((entry) => (
              <li key={entry.key}>
                {entry.label}: {entry.note}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3>Marginal means</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor</th>
                <th>Level</th>
                <th>Mean</th>
              </tr>
            </thead>
            <tbody>
              {result.factor_a_levels.map((level, index) => (
                <tr key={`a-${level}-${index}`}>
                  <td>Factor A</td>
                  <td>{level}</td>
                  <td>{formatNumber(result.factor_a_means[index])}</td>
                </tr>
              ))}
              {result.factor_b_levels.map((level, index) => (
                <tr key={`b-${level}-${index}`}>
                  <td>Factor B</td>
                  <td>{level}</td>
                  <td>{formatNumber(result.factor_b_means[index])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3>Subjects per Factor A group</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor A group</th>
                <th>Complete subjects</th>
                <th>Excluded rows</th>
                <th>Missing cells</th>
                <th>Non-numeric cells</th>
              </tr>
            </thead>
            <tbody>
              {rows.groups.map((group) => (
                <tr key={group.factor_a_index}>
                  <td>{group.title}</td>
                  <td>{group.subjects_used}</td>
                  <td>{group.excluded_rows}</td>
                  <td>{group.excluded_missing_cells}</td>
                  <td>{group.excluded_non_numeric_cells}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
