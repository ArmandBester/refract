import { useState } from "react";

import type {
  AndersonDarlingResult,
  AssumptionCheck,
  ColumnStats,
  DescriptiveParams,
  DescriptiveResult,
  GrubbsResult,
  NormalityTest,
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

export default function DescriptiveResultView({
  result,
}: {
  result: DescriptiveResult;
}) {
  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: confidence level{" "}
        {Number((result.params.confidence_level * 100).toPrecision(6))}%,{" "}
        {result.params.frequency_bins} frequency bins, alpha {result.params.alpha}.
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

      {result.columns.map((column) => (
        <ColumnResult
          key={column.column_index}
          column={column}
          params={result.params}
        />
      ))}
    </div>
  );
}
