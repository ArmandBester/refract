import type {
  AssumptionCheck,
  RepeatedMeasuresSimpleEffectsResult,
  SimpleEffectAdjustment,
} from "../api/client";

const ADJUSTMENT_LABELS: Record<SimpleEffectAdjustment, string> = {
  holm: "Holm",
  bonferroni: "Bonferroni",
  benjamini_hochberg: "Benjamini-Hochberg",
  benjamini_krieger_yekutieli: "Benjamini-Krieger-Yekutieli",
  none: "No adjustment",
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

function formatInterval(lower: number | null, upper: number | null): string {
  if (lower === null || upper === null) return "—";
  return `[${formatNumber(lower)}, ${formatNumber(upper)}]`;
}

function formatRejected(rejected: boolean | null): string {
  if (rejected === null) return "—";
  return rejected ? "Yes" : "No";
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

export default function RepeatedMeasuresSimpleEffectsResultView({
  result,
}: {
  result: RepeatedMeasuresSimpleEffectsResult;
}) {
  const params = result.params;
  const pooledError = params.error_term === "pooled";
  const errorTermLabel = pooledError
    ? "pooled error terms (mixed ANOVA)"
    : "separate error terms (per group and Factor B level)";
  const withinEffectLabel = pooledError ? "d (pooled)" : "d_z";
  const withinEffectCiLabel = pooledError ? "d (pooled) CI" : "d_z CI";
  const adjustmentLabel =
    params.adjustment === "none"
      ? "No adjustment"
      : `${ADJUSTMENT_LABELS[params.adjustment]} adjustment`;
  const rows = result.rows;
  const unavailableSimple = [
    ...result.simple_effects_b
      .filter((effect) => !effect.available)
      .map((effect) => ({
        key: `b-${effect.factor_a_index}`,
        label: `Factor B within ${effect.factor_a_level}`,
        note: effect.note,
      })),
    ...result.simple_effects_a
      .filter((effect) => !effect.available)
      .map((effect) => ({
        key: `a-${effect.factor_b_index}`,
        label: `Factor A at ${effect.factor_b_level}`,
        note: effect.note,
      })),
  ];
  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: {errorTermLabel}, {adjustmentLabel}, alpha {params.alpha},
        confidence level {params.confidence_level}. Confidence intervals are pointwise
        and not adjusted for multiple comparisons.
      </p>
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
        <h3>Simple effect of Factor B within each Factor A group</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor A group</th>
                <th>n</th>
                <th>df1</th>
                <th>df2</th>
                <th>SS between</th>
                <th>SS error</th>
                <th>F</th>
                <th>p-value</th>
                <th>Partial eta squared</th>
              </tr>
            </thead>
            <tbody>
              {result.simple_effects_b.map((effect) => (
                <tr key={effect.factor_a_index}>
                  <td>{effect.factor_a_level}</td>
                  <td>{effect.n}</td>
                  <td>{formatNumber(effect.df1)}</td>
                  <td>{formatNumber(effect.df2)}</td>
                  <td>{formatNumber(effect.ss_between)}</td>
                  <td>{formatNumber(effect.ss_error)}</td>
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
        <h3>Simple effect of Factor A at each Factor B level</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor B level</th>
                <th>n total</th>
                <th>df1</th>
                <th>df2</th>
                <th>SS between</th>
                <th>SS error</th>
                <th>F</th>
                <th>p-value</th>
                <th>Partial eta squared</th>
              </tr>
            </thead>
            <tbody>
              {result.simple_effects_a.map((effect) => (
                <tr key={effect.factor_b_index}>
                  <td>{effect.factor_b_level}</td>
                  <td>{effect.n_total}</td>
                  <td>{formatNumber(effect.df1)}</td>
                  <td>{formatNumber(effect.df2)}</td>
                  <td>{formatNumber(effect.ss_between)}</td>
                  <td>{formatNumber(effect.ss_error)}</td>
                  <td>{formatNumber(effect.statistic)}</td>
                  <td>{formatP(effect.p_value)}</td>
                  <td>{formatNumber(effect.partial_eta_squared)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {unavailableSimple.length > 0 && (
          <ul className="descriptive-notes">
            {unavailableSimple.map((entry) => (
              <li key={entry.key}>
                {entry.label}: {entry.note}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3>Factor B comparisons within each Factor A group (paired t tests)</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor A group</th>
                <th>Comparison</th>
                <th>n pairs</th>
                <th>Mean difference</th>
                <th>CI</th>
                <th>t</th>
                <th>df</th>
                <th>p-value</th>
                <th>Adjusted p</th>
                <th>Significant (adjusted)</th>
                <th>{withinEffectLabel}</th>
                <th>{withinEffectCiLabel}</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {result.within_comparisons.map((item) => (
                <tr
                  key={`${item.factor_a_index}-${item.factor_b_a_index}-${item.factor_b_b_index}`}
                >
                  <td>{item.factor_a_level}</td>
                  <td>
                    {item.factor_b_a_level} vs {item.factor_b_b_level}
                  </td>
                  <td>{item.n_pairs}</td>
                  <td>{formatNumber(item.mean_difference)}</td>
                  <td>{formatInterval(item.ci_lower, item.ci_upper)}</td>
                  <td>{formatNumber(item.statistic)}</td>
                  <td>{formatNumber(item.df)}</td>
                  <td>{formatP(item.p_value)}</td>
                  <td>{formatP(item.p_adjusted)}</td>
                  <td>{formatRejected(item.rejected)}</td>
                  <td>{formatNumber(item.effect_size)}</td>
                  <td>{formatInterval(item.effect_size_ci_lower, item.effect_size_ci_upper)}</td>
                  <td>{item.note ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3>Factor A comparisons at each Factor B level (unpaired t tests)</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor B level</th>
                <th>Comparison</th>
                <th>n A</th>
                <th>n B</th>
                <th>Mean difference</th>
                <th>CI</th>
                <th>t</th>
                <th>df</th>
                <th>p-value</th>
                <th>Adjusted p</th>
                <th>Significant (adjusted)</th>
                <th>Hedges&apos; g</th>
                <th>g CI</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {result.between_comparisons.map((item) => (
                <tr
                  key={`${item.factor_b_index}-${item.factor_a_a_index}-${item.factor_a_b_index}`}
                >
                  <td>{item.factor_b_level}</td>
                  <td>
                    {item.factor_a_a_level} vs {item.factor_a_b_level}
                  </td>
                  <td>{item.n_a}</td>
                  <td>{item.n_b}</td>
                  <td>{formatNumber(item.mean_difference)}</td>
                  <td>{formatInterval(item.ci_lower, item.ci_upper)}</td>
                  <td>{formatNumber(item.statistic)}</td>
                  <td>{formatNumber(item.df)}</td>
                  <td>{formatP(item.p_value)}</td>
                  <td>{formatP(item.p_adjusted)}</td>
                  <td>{formatRejected(item.rejected)}</td>
                  <td>{formatNumber(item.effect_size)}</td>
                  <td>{formatInterval(item.effect_size_ci_lower, item.effect_size_ci_upper)}</td>
                  <td>{item.note ?? ""}</td>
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
