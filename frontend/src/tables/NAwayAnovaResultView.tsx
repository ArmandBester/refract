import type {
  AssumptionCheck,
  NWayAnovaResult,
} from "../api/client";
import AnalysisTableExportButton from "./AnalysisTableExportButton";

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

export default function NAwayAnovaResultView({
  result,
}: {
  result: NWayAnovaResult;
}) {
  const factorColumns = result.factors.map((factor) => factor.column);

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {result.params.alpha}; response {result.response_title};
        factor order: {factorColumns.join(" → ") || "—"}. Rows used: {result.n_rows_used};
        rows excluded: {result.n_rows_excluded}.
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

      <div>
        <h3>Factors</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor</th>
                <th>Levels</th>
                <th>Marginal means</th>
              </tr>
            </thead>
            <tbody>
              {result.factors.map((factor) => (
                <tr key={factor.column_index}>
                  <td>{factor.column}</td>
                  <td>{factor.levels.join(", ")}</td>
                  <td>
                    {factor.levels
                      .map(
                        (level, index) =>
                          `${level}: ${formatNumber(factor.means[index])}`,
                      )
                      .join("; ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3>ANOVA effects</h3>
        <p className="muted">
          Type I sequential sums of squares in the factor order shown. Partial eta
          squared is reported for each effect.
        </p>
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
        <AnalysisTableExportButton
          filenameStem={`${result.table_name}-n-way-anova`}
          columns={[
            "Source",
            "SS",
            "df",
            "MS",
            "F",
            "p-value",
            "Partial eta squared",
          ]}
          rows={result.effects.map((effect) => [
            effect.source,
            effect.ss,
            effect.df,
            effect.ms,
            effect.statistic,
            effect.p_value,
            effect.partial_eta_squared,
          ])}
        />
      </div>

      <div>
        <h3>Cell summaries</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                {factorColumns.map((column) => (
                  <th key={column}>{column}</th>
                ))}
                <th>n</th>
                <th>Mean</th>
                <th>SD</th>
              </tr>
            </thead>
            <tbody>
              {result.cell_summaries.map((cell, index) => (
                <tr key={index}>
                  {cell.levels.map((level, levelIndex) => (
                    <td key={levelIndex}>{level}</td>
                  ))}
                  <td>{cell.n}</td>
                  <td>{formatNumber(cell.mean)}</td>
                  <td>{formatNumber(cell.sd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
