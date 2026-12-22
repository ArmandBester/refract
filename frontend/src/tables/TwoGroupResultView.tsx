import type {
  Alternative,
  AssumptionCheck,
  GroupSummaryResult,
  NormalityTest,
  PairedResult,
  TwoGroupMethod,
  TwoGroupResult,
  TwoGroupTest,
  TwoGroupTestResult,
} from "../api/client";

const TEST_LABELS: Record<TwoGroupTest, string> = {
  student_t: "Student two-sample t test",
  welch_t: "Welch two-sample t test",
  paired_t: "Paired t test",
  mann_whitney: "Mann-Whitney U test",
  wilcoxon: "Wilcoxon signed-rank test",
  ks: "Kolmogorov-Smirnov test",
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

function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${Number((value * 100).toPrecision(6))}%`;
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function methodLabel(method: TwoGroupMethod | null): string {
  if (method === "exact") return "exact";
  if (method === "normal_approximation") return "normal approximation";
  if (method === "asymptotic") return "asymptotic";
  return "—";
}

function alternativeLabel(alternative: Alternative): string {
  if (alternative === "greater") return "greater";
  if (alternative === "less") return "less";
  return "two-sided";
}

function IntervalValue({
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

function NormalityLine({ normality }: { normality: NormalityTest }) {
  if (!normality.available) {
    return (
      <span className="muted">
        not available{normality.note ? `: ${normality.note}` : ""}
      </span>
    );
  }
  return (
    <>
      W = {formatNumber(normality.statistic)}, p = {formatP(normality.p_value)}
    </>
  );
}

function GroupSummary({
  group,
  role,
}: {
  group: GroupSummaryResult;
  role: "A" | "B";
}) {
  return (
    <section className="descriptive-column">
      <div className="row descriptive-column-header">
        <h3>
          Group {role}: {group.title}
        </h3>
        <span className="muted">
          columns {group.column_indices.map((index) => index + 1).join(", ")} · n ={" "}
          {group.n} · missing = {group.missing} · non-numeric = {group.non_numeric}
        </span>
      </div>
      <dl className="stat-grid">
        <div>
          <dt>Mean</dt>
          <dd>{formatNumber(group.mean)}</dd>
        </div>
        <div>
          <dt>SD</dt>
          <dd>{formatNumber(group.sd)}</dd>
        </div>
        <div>
          <dt>Median</dt>
          <dd>{formatNumber(group.median)}</dd>
        </div>
        <div>
          <dt>Shapiro-Wilk normality</dt>
          <dd>
            <NormalityLine normality={group.normality} />
          </dd>
        </div>
      </dl>
      {group.notes.length > 0 && (
        <ul className="descriptive-notes">
          {group.notes.map((note, index) => (
            <li key={index}>{note}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

function PairedSummary({ paired }: { paired: PairedResult }) {
  return (
    <section className="descriptive-column">
      <div className="row descriptive-column-header">
        <h3>Paired rows</h3>
        <span className="muted">
          {paired.pairs_used} of {paired.total_rows} rows complete ·{" "}
          {paired.excluded_rows} excluded
        </span>
      </div>
      <dl className="stat-grid">
        <div>
          <dt>Excluded missing cells</dt>
          <dd>{paired.excluded_missing_cells}</dd>
        </div>
        <div>
          <dt>Excluded non-numeric cells</dt>
          <dd>{paired.excluded_non_numeric_cells}</dd>
        </div>
        <div>
          <dt>Mean difference (A − B)</dt>
          <dd>{formatNumber(paired.mean_difference)}</dd>
        </div>
        <div>
          <dt>SD of differences</dt>
          <dd>{formatNumber(paired.sd_difference)}</dd>
        </div>
        <div>
          <dt>Median difference</dt>
          <dd>{formatNumber(paired.median_difference)}</dd>
        </div>
        <div>
          <dt>Shapiro-Wilk of differences</dt>
          <dd>
            <NormalityLine normality={paired.normality} />
          </dd>
        </div>
      </dl>
    </section>
  );
}

function TestBlock({
  test,
  result,
}: {
  test: TwoGroupTestResult;
  result: TwoGroupResult;
}) {
  const params = result.params;
  if (!test.available) {
    return (
      <p className="muted">
        {TEST_LABELS[params.test]} not available
        {test.note ? `: ${test.note}` : "."}
      </p>
    );
  }
  const ciConfidence =
    test.achieved_confidence_level ?? params.confidence_level;

  if (params.test === "student_t" || params.test === "welch_t" || params.test === "paired_t") {
    const estimateLabel =
      params.test === "paired_t"
        ? "Mean paired difference (A − B)"
        : `Mean difference (${result.group_a.title} − ${result.group_b.title})`;
    const effectLabel =
      params.test === "paired_t" ? "Cohen's d (paired)" : "Cohen's d";
    return (
      <div>
        <h4>{TEST_LABELS[params.test]}</h4>
        <dl className="stat-grid">
          <div>
            <dt>t({formatNumber(test.df)})</dt>
            <dd>{formatNumber(test.statistic)}</dd>
          </div>
          <div>
            <dt>P value</dt>
            <dd>{formatP(test.p_value)}</dd>
          </div>
          <div>
            <dt>{estimateLabel}</dt>
            <dd>{formatNumber(test.estimate)}</dd>
          </div>
          <div>
            <dt>
              {formatPercent(params.confidence_level)}{" "}
              {params.alternative === "two-sided" ? "two-sided" : "one-sided"} CI
            </dt>
            <dd>
              <IntervalValue lower={test.ci_lower} upper={test.ci_upper} />
            </dd>
          </div>
          <div>
            <dt>{effectLabel}</dt>
            <dd>{formatNumber(test.effect_size)}</dd>
          </div>
        </dl>
      </div>
    );
  }

  if (params.test === "mann_whitney") {
    return (
      <div>
        <h4>{TEST_LABELS.mann_whitney}</h4>
        <dl className="stat-grid">
          <div>
            <dt>U</dt>
            <dd>{formatNumber(test.statistic)}</dd>
          </div>
          <div>
            <dt>P value</dt>
            <dd>
              {formatP(test.p_value)} ({methodLabel(test.method)})
            </dd>
          </div>
          <div>
            <dt>Z</dt>
            <dd>{formatNumber(test.z)}</dd>
          </div>
          <div>
            <dt>Hodges-Lehmann estimate</dt>
            <dd>{formatNumber(test.estimate)}</dd>
          </div>
          <div>
            <dt>
              {formatPercent(ciConfidence)} {methodLabel(test.ci_method)} CI
            </dt>
            <dd>
              <IntervalValue lower={test.ci_lower} upper={test.ci_upper} />
            </dd>
          </div>
          <div>
            <dt>Rank-biserial r</dt>
            <dd>{formatNumber(test.effect_size)}</dd>
          </div>
          <div>
            <dt>Observations used</dt>
            <dd>{test.n_used ?? "—"}</dd>
          </div>
          <div>
            <dt>Ties</dt>
            <dd>{test.ties ? "present" : "none"}</dd>
          </div>
        </dl>
      </div>
    );
  }

  if (params.test === "wilcoxon") {
    return (
      <div>
        <h4>{TEST_LABELS.wilcoxon}</h4>
        <dl className="stat-grid">
          <div>
            <dt>V</dt>
            <dd>{formatNumber(test.statistic)}</dd>
          </div>
          <div>
            <dt>P value</dt>
            <dd>
              {formatP(test.p_value)} ({methodLabel(test.method)})
            </dd>
          </div>
          <div>
            <dt>Z</dt>
            <dd>{formatNumber(test.z)}</dd>
          </div>
          <div>
            <dt>Hodges-Lehmann estimate</dt>
            <dd>{formatNumber(test.estimate)}</dd>
          </div>
          <div>
            <dt>
              {formatPercent(ciConfidence)} {methodLabel(test.ci_method)} CI
            </dt>
            <dd>
              <IntervalValue lower={test.ci_lower} upper={test.ci_upper} />
            </dd>
          </div>
          <div>
            <dt>Rank-biserial r</dt>
            <dd>{formatNumber(test.effect_size)}</dd>
          </div>
          <div>
            <dt>Nonzero differences used</dt>
            <dd>{test.n_used ?? "—"}</dd>
          </div>
          <div>
            <dt>Zero differences discarded</dt>
            <dd>{test.zeros}</dd>
          </div>
          <div>
            <dt>Ties</dt>
            <dd>{test.ties ? "present" : "none"}</dd>
          </div>
        </dl>
      </div>
    );
  }

  return (
    <div>
      <h4>{TEST_LABELS.ks}</h4>
      <dl className="stat-grid">
        <div>
          <dt>D</dt>
          <dd>{formatNumber(test.statistic)}</dd>
        </div>
        <div>
          <dt>P value</dt>
          <dd>
            {formatP(test.p_value)} ({methodLabel(test.method)})
          </dd>
        </div>
        <div>
          <dt>Observations used</dt>
          <dd>{test.n_used ?? "—"}</dd>
        </div>
        <div>
          <dt>Ties</dt>
          <dd>{test.ties ? "present" : "none"}</dd>
        </div>
      </dl>
    </div>
  );
}

export default function TwoGroupResultView({ result }: { result: TwoGroupResult }) {
  return (
    <>
      {result && (
            <div className="descriptive-results">
              <p className="muted">
                Options used: {TEST_LABELS[result.params.test]}, Group A &quot;
                {result.group_a.title}&quot;, Group B &quot;
                {result.group_b.title}&quot;, alternative{" "}
                {alternativeLabel(result.params.alternative)}, confidence level{" "}
                {formatPercent(result.params.confidence_level)}, alpha{" "}
                {result.params.alpha}, continuity correction{" "}
                {result.params.continuity_correction ? "on" : "off"}.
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
                  {result.summary.split("\n\n").map((paragraph, index) => (
                    <p key={index}>{paragraph}</p>
                  ))}
                </div>
              </div>

              <div className="descriptive-results">
                <GroupSummary group={result.group_a} role="A" />
                <GroupSummary group={result.group_b} role="B" />
              </div>

              {result.paired && (
                <PairedSummary paired={result.paired} />
              )}

              <TestBlock test={result.test} result={result} />

              {result.test.note && (
                <p className="muted">Note: {result.test.note}</p>
              )}
            </div>
          )}
    </>
  );
}
