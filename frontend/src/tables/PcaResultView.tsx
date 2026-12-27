import type { ReactNode } from "react";

import type { AssumptionCheck, PcaResult } from "../api/client";
import AnalysisFigureExportControls from "./AnalysisFigureExportControls";
import AnalysisTableExportButton from "./AnalysisTableExportButton";
import PlotlyChart from "./PlotlyChart";

function formatNumber(value: number | null | undefined, digits = 6): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  return Number(value.toPrecision(digits)).toString();
}

function formatPercent(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function flagLabel(value: boolean | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return value ? "Yes" : "No";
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

export default function PcaResultView({ result }: { result: PcaResult }) {
  const params = result.params;
  const parallel = result.parallel_analysis;
  const selectedColumns = result.column_titles.join(", ");
  const componentColumns = result.loadings.map(
    (component) => `PC${component.component}`,
  );
  const parallelRetained =
    parallel.available && parallel.retained_components !== null
      ? String(parallel.retained_components)
      : "—";

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: correlation PCA; variables: {selectedColumns || "—"};
        components requested: {params.components}; parallel analysis:{" "}
        {params.parallel_analysis
          ? `on (${params.parallel_replicates} replicates, ${params.parallel_percentile}th percentile, seed ${params.seed})`
          : "off"}
        .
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

      {!result.available ? (
        <p className="muted">
          Not available{result.note ? `: ${result.note}` : "."}
        </p>
      ) : (
        <>
          <h3>Fit</h3>
          <dl className="stat-grid">
            <Stat label="Rows used" value={result.n_rows_used} />
            <Stat label="Rows excluded" value={result.n_rows_excluded} />
            <Stat label="Selected variables" value={result.column_titles.length} />
            <Stat
              label="Components with positive variance"
              value={result.available_components}
            />
            <Stat label="Reported components" value={result.reported_components} />
            <Stat label="Kaiser retained" value={result.kaiser.retained_components} />
            <Stat label="Parallel retained" value={parallelRetained} />
          </dl>
          {result.n_rows_excluded > 0 && (
            <p className="muted">
              Rows with a blank or non-numeric selected value are excluded listwise.
            </p>
          )}

          <h4>Eigenvalues and variance</h4>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Component</th>
                  <th>Eigenvalue</th>
                  <th>Variance explained</th>
                  <th>Cumulative</th>
                  <th>Kaiser</th>
                  <th>Parallel</th>
                  <th>Parallel threshold</th>
                </tr>
              </thead>
              <tbody>
                {result.eigenvalues.map((entry, index) => (
                  <tr key={entry.component}>
                    <td>PC{entry.component}</td>
                    <td>{formatNumber(entry.eigenvalue)}</td>
                    <td>{formatPercent(entry.proportion_of_variance)}</td>
                    <td>{formatPercent(entry.cumulative_proportion)}</td>
                    <td>{flagLabel(entry.kaiser_retained)}</td>
                    <td>{flagLabel(entry.parallel_retained)}</td>
                    <td>
                      {parallel.available
                        ? formatNumber(parallel.thresholds[index])
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <AnalysisTableExportButton
            filenameStem={`${result.table_name}-pca-eigenvalues`}
            columns={[
              "Component",
              "Eigenvalue",
              "Proportion of variance",
              "Cumulative proportion",
              "Kaiser retained",
              "Parallel retained",
              "Parallel threshold",
            ]}
            rows={result.eigenvalues.map((entry, index) => [
              entry.component,
              entry.eigenvalue,
              entry.proportion_of_variance,
              entry.cumulative_proportion,
              flagLabel(entry.kaiser_retained),
              flagLabel(entry.parallel_retained),
              parallel.available ? parallel.thresholds[index] : null,
            ])}
          />

          <h4>Parallel analysis</h4>
          {parallel.available ? (
            <p className="muted">
              Horn parallel analysis used {parallel.replicates} random standard-normal
              sample(s) at the {parallel.percentile}th percentile with seed {parallel.seed}.
              It retains {parallelRetained} component(s).
            </p>
          ) : (
            <p className="muted">
              {parallel.note ?? "Parallel analysis is not available."}
            </p>
          )}

          <h4>Loadings</h4>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Variable</th>
                  {componentColumns.map((label) => (
                    <th key={label}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.variables.map((variable, variableIndex) => (
                  <tr key={variable.column_index}>
                    <td>{variable.column}</td>
                    {result.loadings.map((component) => (
                      <td key={component.component}>
                        {formatNumber(component.loadings[variableIndex].loading)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <AnalysisTableExportButton
            filenameStem={`${result.table_name}-pca-loadings`}
            columns={["Variable", ...componentColumns]}
            rows={result.variables.map((variable, variableIndex) => [
              variable.column,
              ...result.loadings.map(
                (component) => component.loadings[variableIndex].loading,
              ),
            ])}
          />

          <h4>Scores</h4>
          <p className="muted">
            Scores use the original table row numbers. Kaiser and parallel-analysis
            retention compare eigenvalues on the correlation matrix.
          </p>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Row</th>
                  {componentColumns.map((label) => (
                    <th key={label}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.scores.map((score) => (
                  <tr key={score.row_index}>
                    <td>{score.row_index + 1}</td>
                    {score.scores.map((value, index) => (
                      <td key={index}>{formatNumber(value)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <AnalysisTableExportButton
            filenameStem={`${result.table_name}-pca-scores`}
            columns={["Row", ...componentColumns]}
            rows={result.scores.map((score) => [
              score.row_index + 1,
              ...score.scores,
            ])}
          />

          {result.scree_plot && (
            <div>
              <h3>Scree plot</h3>
              <PlotlyChart figure={result.scree_plot} />
              <AnalysisFigureExportControls
                figure={result.scree_plot}
                filenameStem={`${result.table_name}-pca-scree`}
              />
            </div>
          )}

          {result.loadings_plot && (
            <div>
              <h3>Loadings plot</h3>
              <PlotlyChart figure={result.loadings_plot} />
              <AnalysisFigureExportControls
                figure={result.loadings_plot}
                filenameStem={`${result.table_name}-pca-loadings-plot`}
              />
            </div>
          )}

          {result.biplot && (
            <div>
              <h3>Biplot</h3>
              <p className="muted">
                Distance biplot: raw component scores and unit-length loading vectors for
                PC1 and PC2.
              </p>
              <PlotlyChart figure={result.biplot} />
              <AnalysisFigureExportControls
                figure={result.biplot}
                filenameStem={`${result.table_name}-pca-biplot`}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}
