import type { PartsOfWholeResult } from "../api/client";
import { checkStatusLabel, formatNumber } from "./nonlinearComparisonFormat";

export default function PartsOfWholeResultView({
  result,
}: {
  result: PartsOfWholeResult;
}) {
  const rows = result.rows;

  return (
    <div className="descriptive-results">
      <p className="muted">Options used: none.</p>

      <div>
        <h3>Data summary</h3>
        <dl className="stat-grid">
          <div>
            <dt>Total</dt>
            <dd>{formatNumber(result.total)}</dd>
          </div>
          <div>
            <dt>Rows used</dt>
            <dd>{rows.used_rows}</dd>
          </div>
          <div>
            <dt>Ignored blank rows</dt>
            <dd>{rows.ignored_rows}</dd>
          </div>
        </dl>
        {result.notes.length > 0 && (
          <ul className="muted">
            {result.notes.map((note, index) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        )}
      </div>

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
        <h3>Slices</h3>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Label</th>
                <th>Value</th>
                <th>Proportion</th>
                <th>Percent</th>
              </tr>
            </thead>
            <tbody>
              {result.slices.map((slice, index) => (
                <tr key={index}>
                  <td>{slice.label}</td>
                  <td>{formatNumber(slice.value)}</td>
                  <td>{formatNumber(slice.proportion, 4)}</td>
                  <td>
                    {slice.percent === null
                      ? "not available"
                      : `${formatNumber(slice.percent, 4)}%`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
