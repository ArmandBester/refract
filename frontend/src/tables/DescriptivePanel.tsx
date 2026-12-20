import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeDescriptive,
  type AndersonDarlingResult,
  type AssumptionCheck,
  type ColumnStats,
  type DescriptiveParams,
  type GrubbsResult,
  type NormalityTest,
} from "../api/client";

const DEFAULT_PARAMS: DescriptiveParams = {
  confidence_level: 0.95,
  frequency_bins: 10,
  alpha: 0.05,
};

interface DraftParams {
  confidencePercent: string;
  frequencyBins: string;
  alpha: string;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Descriptive statistics could not be computed.";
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

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function NormalityRow({
  name,
  statisticLabel,
  test,
}: {
  name: string;
  statisticLabel: string;
  test: NormalityTest;
}) {
  return (
    <tr>
      <th scope="row">{name}</th>
      {test.available ? (
        <>
          <td>
            {statisticLabel} = {formatNumber(test.statistic)}
          </td>
          <td>p = {formatP(test.p_value)}</td>
        </>
      ) : (
        <td colSpan={2} className="muted">
          Not available{test.note ? `: ${test.note}` : ""}
        </td>
      )}
    </tr>
  );
}

function AndersonDarlingRow({ test }: { test: AndersonDarlingResult }) {
  const critical5 = test.critical_values.find(
    (item) => Math.abs(item.significance - 0.05) < 1e-12,
  );
  return (
    <tr>
      <th scope="row">Anderson-Darling</th>
      {test.available ? (
        <>
          <td>A² = {formatNumber(test.statistic)}</td>
          <td>
            5% critical value = {formatNumber(critical5?.value)}
            {test.statistic !== null &&
              critical5 !== undefined &&
              (test.statistic > critical5.value ? " (exceeded)" : " (not exceeded)")}
          </td>
        </>
      ) : (
        <td colSpan={2} className="muted">
          Not available{test.note ? `: ${test.note}` : ""}
        </td>
      )}
    </tr>
  );
}

function GrubbsBlock({ grubbs }: { grubbs: GrubbsResult }) {
  if (!grubbs.available) {
    return (
      <p className="muted">
        Grubbs test not available{grubbs.note ? `: ${grubbs.note}` : "."}
      </p>
    );
  }
  return (
    <div className="grubbs-result">
      <h4>Grubbs outlier test</h4>
      <p>
        G = {formatNumber(grubbs.statistic)}, critical value ={" "}
        {formatNumber(grubbs.critical_value)} at alpha = {grubbs.alpha}, p ={" "}
        {formatP(grubbs.p_value)}.{" "}
        {grubbs.is_outlier ? (
          <strong>
            Outlier detected: row {(grubbs.row_index ?? 0) + 1} (value{" "}
            {formatNumber(grubbs.value)}).
          </strong>
        ) : (
          <span>No outlier detected.</span>
        )}
      </p>
    </div>
  );
}

function QQDetails({ column }: { column: ColumnStats }) {
  const [open, setOpen] = useState(false);
  if (column.qq.length === 0) return null;
  return (
    <details
      className="frequency-details"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary>QQ data ({column.qq.length} points)</summary>
      {open && (
        <div className="table-scroll qq-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Theoretical quantile</th>
                <th scope="col">Sample value</th>
              </tr>
            </thead>
            <tbody>
              {column.qq.map((point, index) => (
                <tr key={index}>
                  <td>{formatNumber(point.theoretical)}</td>
                  <td>{formatNumber(point.sample)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  );
}

function ColumnResult({
  column,
  params,
}: {
  column: ColumnStats;
  params: DescriptiveParams;
}) {
  const confidenceLabel = `${Number((params.confidence_level * 100).toPrecision(6))}%`;
  return (
    <section className="descriptive-column">
      <div className="row descriptive-column-header">
        <h3>{column.title}</h3>
        <span className="muted">
          n = {column.n} · missing = {column.missing} · non-numeric = {column.non_numeric}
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
          <dt>SEM</dt>
          <dd>{formatNumber(column.sem)}</dd>
        </div>
        <div>
          <dt>{confidenceLabel} CI</dt>
          <dd>
            {formatNumber(column.ci_lower)} to {formatNumber(column.ci_upper)}
          </dd>
        </div>
        <div>
          <dt>Median</dt>
          <dd>{formatNumber(column.median)}</dd>
        </div>
        <div>
          <dt>Q1 / Q3</dt>
          <dd>
            {formatNumber(column.q1)} / {formatNumber(column.q3)}
          </dd>
        </div>
        <div>
          <dt>Minimum / Maximum</dt>
          <dd>
            {formatNumber(column.min)} / {formatNumber(column.max)}
          </dd>
        </div>
        <div>
          <dt>CV</dt>
          <dd>{column.cv_percent === null ? "—" : `${formatNumber(column.cv_percent)}%`}</dd>
        </div>
        <div>
          <dt>Skewness</dt>
          <dd>{formatNumber(column.skewness)}</dd>
        </div>
        <div>
          <dt>Kurtosis</dt>
          <dd>{formatNumber(column.kurtosis)}</dd>
        </div>
        <div>
          <dt>Geometric mean</dt>
          <dd>{formatNumber(column.geometric_mean)}</dd>
        </div>
      </dl>

      <div className="descriptive-tests">
        <h4>Normality tests</h4>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Test</th>
                <th scope="col">Statistic</th>
                <th scope="col">P value / critical value</th>
              </tr>
            </thead>
            <tbody>
              <NormalityRow
                name="Shapiro-Wilk"
                statisticLabel="W"
                test={column.shapiro_wilk}
              />
              <NormalityRow
                name="D'Agostino K²"
                statisticLabel="K²"
                test={column.d_agostino_k2}
              />
              <AndersonDarlingRow test={column.anderson_darling} />
              <NormalityRow
                name="Kolmogorov-Smirnov"
                statisticLabel="D"
                test={column.kolmogorov_smirnov}
              />
            </tbody>
          </table>
        </div>
        {column.kolmogorov_smirnov.available && column.kolmogorov_smirnov.note && (
          <p className="muted">{column.kolmogorov_smirnov.note}.</p>
        )}
        <GrubbsBlock grubbs={column.grubbs} />
      </div>

      {column.frequency.length > 0 && (
        <details className="frequency-details">
          <summary>
            Frequency distribution ({column.frequency.length}{" "}
            {column.frequency.length === 1 ? "bin" : "bins"})
          </summary>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Lower</th>
                  <th scope="col">Upper</th>
                  <th scope="col">Count</th>
                </tr>
              </thead>
              <tbody>
                {column.frequency.map((bin, index) => (
                  <tr key={index}>
                    <td>{formatNumber(bin.lower)}</td>
                    <td>{formatNumber(bin.upper)}</td>
                    <td>{bin.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      <QQDetails column={column} />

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

export default function DescriptivePanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    confidencePercent: "95",
    frequencyBins: "10",
    alpha: "0.05",
  });
  const [applied, setApplied] = useState<DescriptiveParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["descriptive", tableId, revision, applied],
    queryFn: () => computeDescriptive(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    const frequencyBins = Number(draft.frequencyBins);
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(confidencePercent) || confidencePercent <= 0 || confidencePercent >= 100) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (!Number.isInteger(frequencyBins) || frequencyBins < 1 || frequencyBins > 200) {
      setFormError("Frequency bins must be an integer from 1 to 200.");
      return;
    }
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      frequency_bins: frequencyBins,
      alpha,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Descriptive statistics</h2>
          <p className="muted">
            Computed on the server from the saved table. Edit cells above and results update after
            each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="descriptive-confidence">Confidence level (%)</label>
          <input
            id="descriptive-confidence"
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
          <label htmlFor="descriptive-bins">Frequency bins</label>
          <input
            id="descriptive-bins"
            type="number"
            min="1"
            max="200"
            step="1"
            value={draft.frequencyBins}
            onChange={(event) => setDraft({ ...draft, frequencyBins: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="descriptive-alpha">Alpha</label>
          <input
            id="descriptive-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing descriptive statistics…</p>}

      {resultQuery.data && (
        <div className="descriptive-results">
          <p className="muted">
            Options used: confidence level{" "}
            {Number((resultQuery.data.params.confidence_level * 100).toPrecision(6))}%,{" "}
            {resultQuery.data.params.frequency_bins} frequency bins, alpha{" "}
            {resultQuery.data.params.alpha}.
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
