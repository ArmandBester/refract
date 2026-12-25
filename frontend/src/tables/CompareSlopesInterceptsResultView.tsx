import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  CompareSlopesInterceptsResult,
  RegressionComparisonTest,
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

function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function TestSection({ title, test }: { title: string; test: RegressionComparisonTest }) {
  return (
    <section className="descriptive-column">
      <h3>{title}</h3>
      {test.available ? (
        <dl className="stat-grid">
          <Stat
            label="F statistic"
            value={`F(${test.df1}, ${test.df2}) = ${formatNumber(test.f_statistic)}`}
          />
          <Stat label="p-value" value={formatP(test.p_value)} />
          <Stat
            label="Full model residual SS"
            value={formatNumber(test.full_residual_sum_of_squares)}
          />
          <Stat
            label="Reduced model residual SS"
            value={formatNumber(test.reduced_residual_sum_of_squares)}
          />
        </dl>
      ) : (
        <p className="muted">Not available{test.note ? `: ${test.note}` : "."}</p>
      )}
      {test.available && test.note && <p className="muted">{test.note}</p>}
    </section>
  );
}

export default function CompareSlopesInterceptsResultView({
  result,
}: {
  result: CompareSlopesInterceptsResult;
}) {
  const params = result.params;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}. X = {result.x_column_title}, Y columns ={" "}
        {result.lines.map((line) => line.title).join(", ")}.
      </p>

      <div>
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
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

      <section className="descriptive-column">
        <h3>Lines</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Y column</th>
                <th>n pairs</th>
                <th>Missing</th>
                <th>Non-numeric</th>
                <th>Slope</th>
                <th>Intercept</th>
                <th>Residual df</th>
              </tr>
            </thead>
            <tbody>
              {result.lines.map((line) => (
                <tr key={line.column_index}>
                  <td>{line.title}</td>
                  <td>{line.n_pairs}</td>
                  <td>{line.missing_pairs}</td>
                  <td>{line.non_numeric_pairs}</td>
                  <td>{formatNumber(line.slope)}</td>
                  <td>{formatNumber(line.intercept)}</td>
                  <td>{formatNumber(line.residual_degrees_of_freedom)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {result.lines.some((line) => !line.available) && (
          <ul className="check-list">
            {result.lines
              .filter((line) => !line.available)
              .map((line) => (
                <li key={line.column_index} className="muted">
                  <strong>{line.title}:</strong>{" "}
                  {line.note ?? "The line fit is not available."}
                </li>
              ))}
          </ul>
        )}
      </section>

      <section className="descriptive-column">
        <h3>Parallel fit</h3>
        {result.parallel_fit.available ? (
          <dl className="stat-grid">
            <Stat
              label="Common slope"
              value={formatNumber(result.parallel_fit.common_slope)}
            />
            {result.parallel_fit.intercepts.map((line) => (
              <Stat
                key={line.title}
                label={`${line.title} intercept`}
                value={formatNumber(line.intercept)}
              />
            ))}
          </dl>
        ) : (
          <p className="muted">
            Not available{result.parallel_fit.note ? `: ${result.parallel_fit.note}` : "."}
          </p>
        )}
      </section>

      <TestSection title="Slope comparison" test={result.slope_test} />
      <TestSection title="Intercept comparison" test={result.intercept_test} />

      {result.lines.map((line) => (
        <section key={line.column_index} className="descriptive-column">
          <h3>{line.title} residual diagnostics</h3>
          <dl className="stat-grid">
            <Stat
              label="Shapiro-Wilk statistic"
              value={formatNumber(line.diagnostics.shapiro_wilk_statistic)}
            />
            <Stat
              label="Shapiro-Wilk p-value"
              value={formatP(line.diagnostics.shapiro_wilk_p_value)}
            />
            <Stat label="Runs" value={formatNumber(line.diagnostics.runs)} />
            <Stat
              label="Expected runs"
              value={formatNumber(line.diagnostics.expected_runs)}
            />
            <Stat label="Runs z" value={formatNumber(line.diagnostics.runs_z)} />
            <Stat label="Runs p-value" value={formatP(line.diagnostics.runs_p_value)} />
          </dl>
        </section>
      ))}
    </div>
  );
}
