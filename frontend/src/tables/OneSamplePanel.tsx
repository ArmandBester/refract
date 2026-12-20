import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeOneSample,
  type Alternative,
  type AssumptionCheck,
  type OneSampleColumnResult,
  type OneSampleParams,
  type OneSampleTest,
} from "../api/client";

const DEFAULT_PARAMS: OneSampleParams = {
  test: "t",
  null_value: 0,
  alternative: "two-sided",
  confidence_level: 0.95,
  alpha: 0.05,
  continuity_correction: true,
};

interface DraftParams {
  test: OneSampleTest;
  nullValue: string;
  alternative: Alternative;
  confidencePercent: string;
  alpha: string;
  continuityCorrection: boolean;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "One-sample tests could not be computed.";
}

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

function alternativeLabel(alternative: Alternative): string {
  if (alternative === "greater") return "greater than null";
  if (alternative === "less") return "less than null";
  return "two-sided";
}

function methodLabel(method: "exact" | "normal_approximation" | null): string {
  if (method === "exact") return "exact";
  if (method === "normal_approximation") return "normal approximation";
  return "—";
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

function TestBlock({
  column,
  params,
}: {
  column: OneSampleColumnResult;
  params: OneSampleParams;
}) {
  if (params.test === "t") {
    const result = column.t_test;
    if (!result) return <p className="muted">No t test result was produced.</p>;
    if (!result.available) {
      return (
        <p className="muted">
          One-sample t test not available{result.note ? `: ${result.note}` : "."}
        </p>
      );
    }
    return (
      <div>
        <h4>One-sample t test</h4>
        <dl className="stat-grid">
          <div>
            <dt>t({result.df})</dt>
            <dd>{formatNumber(result.statistic)}</dd>
          </div>
          <div>
            <dt>P value</dt>
            <dd>{formatP(result.p_value)}</dd>
          </div>
          <div>
            <dt>Mean difference</dt>
            <dd>{formatNumber(result.mean_difference)}</dd>
          </div>
          <div>
            <dt>
              {params.alternative === "two-sided"
                ? `${formatPercent(params.confidence_level)} CI`
                : `${formatPercent(params.confidence_level)} one-sided interval`}
            </dt>
            <dd>
              <IntervalValue
                lower={result.ci_lower}
                upper={result.ci_upper}
              />
            </dd>
          </div>
          <div>
            <dt>Cohen&apos;s d</dt>
            <dd>{formatNumber(result.effect_size)}</dd>
          </div>
        </dl>
      </div>
    );
  }

  const result = column.wilcoxon;
  if (!result) return <p className="muted">No Wilcoxon result was produced.</p>;
  if (!result.available) {
    return (
      <p className="muted">
        Wilcoxon signed-rank test not available{result.note ? `: ${result.note}` : "."}
      </p>
    );
  }
  const ciConfidence =
    result.achieved_confidence_level ?? params.confidence_level;
  return (
    <div>
      <h4>Wilcoxon signed-rank test</h4>
      <dl className="stat-grid">
        <div>
          <dt>V</dt>
          <dd>{formatNumber(result.statistic)}</dd>
        </div>
        <div>
          <dt>P value</dt>
          <dd>
            {formatP(result.p_value)} ({methodLabel(result.method)})
          </dd>
        </div>
        <div>
          <dt>Z</dt>
          <dd>{formatNumber(result.z)}</dd>
        </div>
        <div>
          <dt>Hodges-Lehmann estimate</dt>
          <dd>{formatNumber(result.pseudo_median)}</dd>
        </div>
        <div>
          <dt>
            {formatPercent(ciConfidence)}{" "}
            {oneSidedLabel(params.alternative)}
            CI
          </dt>
          <dd>
            <IntervalValue
              lower={result.ci_lower}
              upper={result.ci_upper}
            />{" "}
            <span className="muted">({methodLabel(result.ci_method)})</span>
          </dd>
        </div>
        <div>
          <dt>Rank-biserial r</dt>
          <dd>{formatNumber(result.effect_size)}</dd>
        </div>
        <div>
          <dt>Nonzero differences used</dt>
          <dd>{result.n_used}</dd>
        </div>
        <div>
          <dt>Zero differences discarded</dt>
          <dd>{result.zeros}</dd>
        </div>
        <div>
          <dt>Ties</dt>
          <dd>{result.ties ? "present" : "none"}</dd>
        </div>
      </dl>
    </div>
  );
}

function oneSidedLabel(alternative: Alternative): string {
  if (alternative === "two-sided") return "two-sided";
  return alternative === "greater" ? "lower-bound" : "upper-bound";
}

function ColumnResult({
  column,
  params,
}: {
  column: OneSampleColumnResult;
  params: OneSampleParams;
}) {
  return (
    <section className="descriptive-column">
      <div className="row descriptive-column-header">
        <h3>{column.title}</h3>
        <span className="muted">
          n = {column.n} · missing = {column.missing} · non-numeric ={" "}
          {column.non_numeric}
        </span>
      </div>

      <dl className="stat-grid">
        <div>
          <dt>Mean</dt>
          <dd>{formatNumber(column.mean)}</dd>
        </div>
        <div>
          <dt>SD</dt>
          <dd>{formatNumber(column.sd)}</dd>
        </div>
        <div>
          <dt>Median</dt>
          <dd>{formatNumber(column.median)}</dd>
        </div>
        <div>
          <dt>Shapiro-Wilk normality</dt>
          <dd>
            {column.normality.available ? (
              <>
                W = {formatNumber(column.normality.statistic)}, p ={" "}
                {formatP(column.normality.p_value)}
              </>
            ) : (
              <span className="muted">
                not available
                {column.normality.note ? `: ${column.normality.note}` : ""}
              </span>
            )}
          </dd>
        </div>
      </dl>

      <TestBlock column={column} params={params} />

      {column.notes.length > 0 && (
        <ul className="descriptive-notes">
          {column.notes.map((note, index) => (
            <li key={index}>{note}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function OneSamplePanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    test: "t",
    nullValue: "0",
    alternative: "two-sided",
    confidencePercent: "95",
    alpha: "0.05",
    continuityCorrection: true,
  });
  const [applied, setApplied] = useState<OneSampleParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["one-sample", tableId, revision, applied],
    queryFn: () => computeOneSample(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const nullValue = Number(draft.nullValue);
    const confidencePercent = Number(draft.confidencePercent);
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(nullValue)) {
      setFormError("Null value must be a finite number.");
      return;
    }
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      test: draft.test,
      null_value: nullValue,
      alternative: draft.alternative,
      confidence_level: confidencePercent / 100,
      alpha,
      continuity_correction: draft.continuityCorrection,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>One-sample t and Wilcoxon tests</h2>
          <p className="muted">
            Compares each column with an explicit null value. Computed on the server from
            the saved table; results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="one-sample-test">Test</label>
          <select
            id="one-sample-test"
            value={draft.test}
            onChange={(event) =>
              setDraft({ ...draft, test: event.target.value as OneSampleTest })
            }
          >
            <option value="t">One-sample t test</option>
            <option value="wilcoxon">Wilcoxon signed-rank</option>
          </select>
        </div>
        <div>
          <label htmlFor="one-sample-null">Null value</label>
          <input
            id="one-sample-null"
            type="number"
            step="any"
            value={draft.nullValue}
            onChange={(event) => setDraft({ ...draft, nullValue: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="one-sample-alternative">Alternative</label>
          <select
            id="one-sample-alternative"
            value={draft.alternative}
            onChange={(event) =>
              setDraft({ ...draft, alternative: event.target.value as Alternative })
            }
          >
            <option value="two-sided">Two-sided</option>
            <option value="greater">Greater than null</option>
            <option value="less">Less than null</option>
          </select>
        </div>
        <div>
          <label htmlFor="one-sample-confidence">Confidence level (%)</label>
          <input
            id="one-sample-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={draft.confidencePercent}
            onChange={(event) =>
              setDraft({ ...draft, confidencePercent: event.target.value })
            }
          />
        </div>
        <div>
          <label htmlFor="one-sample-alpha">Alpha</label>
          <input
            id="one-sample-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="one-sample-cc" className="inline-check">
            <input
              id="one-sample-cc"
              type="checkbox"
              checked={draft.continuityCorrection}
              onChange={(event) =>
                setDraft({ ...draft, continuityCorrection: event.target.checked })
              }
            />
            Continuity correction
          </label>
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing one-sample tests…</p>}

      {resultQuery.data && (
        <div className="descriptive-results">
          <p className="muted">
            Options used:{" "}
            {resultQuery.data.params.test === "t"
              ? "one-sample t test"
              : "Wilcoxon signed-rank test"}
            , null value {formatNumber(resultQuery.data.params.null_value)},{" "}
            {alternativeLabel(resultQuery.data.params.alternative)}, confidence level{" "}
            {formatPercent(resultQuery.data.params.confidence_level)}, alpha{" "}
            {resultQuery.data.params.alpha}, continuity correction{" "}
            {resultQuery.data.params.continuity_correction ? "on" : "off"}.
          </p>

          <div>
            <h3>Assumption checks</h3>
            <ul className="check-list">
              {resultQuery.data.checks.map((check) => (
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
              {resultQuery.data.summary.split("\n\n").map((paragraph, index) => (
                <p key={index}>{paragraph}</p>
              ))}
            </div>
          </div>

          {resultQuery.data.columns.map((column) => (
            <ColumnResult
              key={column.column_index}
              column={column}
              params={resultQuery.data.params}
            />
          ))}
        </div>
      )}
    </section>
  );
}
