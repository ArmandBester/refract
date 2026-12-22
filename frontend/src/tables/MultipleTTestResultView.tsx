import type {
  AssumptionCheck,
  MultipleTAdjustment,
  MultipleTComparison,
  MultipleTResult,
  MultipleTTest,
} from "../api/client";

const TEST_LABELS: Record<MultipleTTest, string> = {
  student_t: "Student two-sample t test",
  welch_t: "Welch two-sample t test",
};

const ADJUSTMENT_LABELS: Record<MultipleTAdjustment, string> = {
  benjamini_hochberg: "Benjamini-Hochberg",
  benjamini_krieger_yekutieli: "Benjamini-Krieger-Yekutieli",
  bonferroni: "Bonferroni",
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

function formatPercent(value: number): string {
  return `${Number((value * 100).toPrecision(6))}%`;
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function rejectedLabel(value: boolean | null): string {
  if (value === null) return "—";
  return value ? "yes" : "no";
}

function Interval({
  lower,
  upper,
}: {
  lower: number | null;
  upper: number | null;
}) {
  if (lower === null && upper === null) return <span>—</span>;
  if (lower !== null && upper !== null) {
    return (
      <span>
        {formatNumber(lower)} to {formatNumber(upper)}
      </span>
    );
  }
  if (lower !== null) return <span>lower bound {formatNumber(lower)}</span>;
  return <span>upper bound {formatNumber(upper)}</span>;
}

function ComparisonRow({
  comparison,
  confidenceLevel,
}: {
  comparison: MultipleTComparison;
  confidenceLevel: number;
}) {
  if (!comparison.available) {
    return (
      <tr>
        <td>
          {comparison.group_a_title} vs {comparison.group_b_title}
        </td>
        <td colSpan={7} className="muted">
          Not available{comparison.note ? `: ${comparison.note}` : "."}
        </td>
      </tr>
    );
  }
  return (
    <tr>
      <td>
        {comparison.group_a_title} vs {comparison.group_b_title}
      </td>
      <td>{formatNumber(comparison.estimate)}</td>
      <td>
        <Interval lower={comparison.ci_lower} upper={comparison.ci_upper} />{" "}
        <span className="muted">({formatPercent(confidenceLevel)})</span>
      </td>
      <td>
        t({formatNumber(comparison.df)}) = {formatNumber(comparison.statistic)}
      </td>
      <td>{formatP(comparison.p_value)}</td>
      <td>{formatP(comparison.adjusted_p_value)}</td>
      <td>{formatNumber(comparison.effect_size)}</td>
      <td>{rejectedLabel(comparison.rejected)}</td>
    </tr>
  );
}

export default function MultipleTTestResultView({
  result,
}: {
  result: MultipleTResult;
}) {
  const params = result.params;
  const adjustment = result.adjustment;
  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: {TEST_LABELS[params.test]},{" "}
        {params.comparison_mode === "all_pairs"
          ? "all pairwise comparisons"
          : `comparison with control group #${params.control_group + 1}`}
        , alternative {params.alternative}, confidence level{" "}
        {formatPercent(params.confidence_level)}, alpha {params.alpha},{" "}
        {ADJUSTMENT_LABELS[params.adjustment]} adjustment.
      </p>

      <div>
        <h3>Multiple-comparison adjustment</h3>
        <dl className="stat-grid">
          <div>
            <dt>Method</dt>
            <dd>{ADJUSTMENT_LABELS[adjustment.method]}</dd>
          </div>
          <div>
            <dt>Requested / defined comparisons</dt>
            <dd>
              {adjustment.total_comparisons} / {adjustment.family_size}
            </dd>
          </div>
          <div>
            <dt>Raw p ≤ alpha</dt>
            <dd>{adjustment.raw_rejections}</dd>
          </div>
          <div>
            <dt>Adjusted p ≤ alpha</dt>
            <dd>{adjustment.adjusted_rejections}</dd>
          </div>
        </dl>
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
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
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
      </div>

      <div>
        <h3>Comparisons</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Comparison (A − B)</th>
                <th>Mean difference</th>
                <th>Unadjusted CI</th>
                <th>t test</th>
                <th>Raw p</th>
                <th>Adjusted p</th>
                <th>Cohen&apos;s d</th>
                <th>Rejected at alpha</th>
              </tr>
            </thead>
            <tbody>
              {result.comparisons.map((comparison) => (
                <ComparisonRow
                  key={comparison.comparison_index}
                  comparison={comparison}
                  confidenceLevel={params.confidence_level}
                />
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
