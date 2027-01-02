import type { NestedResult } from "../api/client";
import AnalysisFigureExportControls from "./AnalysisFigureExportControls";
import PlotlyChart from "./PlotlyChart";

export default function NestedResultView({ result }: { result: NestedResult }) {
  return (
    <div className="analysis-result">
      <p>{result.summary}</p>
      <p>
        Subcolumn variance: {result.subcolumn_variance?.toFixed(4) ?? "NA"}; residual
        variance: {result.residual_variance?.toFixed(4) ?? "NA"}
      </p>
      <p>
        Groups: {result.rows.groups}, subcolumns: {result.rows.subcolumns}, observations:{" "}
        {result.rows.observations}
      </p>
      <section>
        <h4>Fixed effects</h4>
        <table>
          <thead>
            <tr>
              <th>Group</th>
              <th>Estimate</th>
              <th>SE</th>
              <th>p</th>
            </tr>
          </thead>
          <tbody>
            {result.fixed_effects.map((item) => (
              <tr key={item.group_index}>
                <td>{item.title}</td>
                <td>{item.estimate?.toFixed(4) ?? "NA"}</td>
                <td>{item.standard_error?.toFixed(4) ?? "NA"}</td>
                <td>{item.p_value?.toFixed(4) ?? "NA"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h4>Contrasts</h4>
        <table>
          <thead>
            <tr>
              <th>A</th>
              <th>B</th>
              <th>Estimate</th>
              <th>p (adj)</th>
            </tr>
          </thead>
          <tbody>
            {result.contrasts.map((item, index) => (
              <tr key={index}>
                <td>{item.group_a_title}</td>
                <td>{item.group_b_title}</td>
                <td>{item.estimate?.toFixed(4) ?? "NA"}</td>
                <td>{item.p_adjusted?.toFixed(4) ?? "NA"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {result.residual_plot && (
        <section>
          <h4>Residual plot</h4>
          <PlotlyChart figure={result.residual_plot} />
          <AnalysisFigureExportControls
            figure={result.residual_plot}
            filenameStem={`${result.table_name}-nested-residual-plot`}
          />
        </section>
      )}
      {result.qq_plot && (
        <section>
          <h4>Q-Q plot</h4>
          <PlotlyChart figure={result.qq_plot} />
          <AnalysisFigureExportControls
            figure={result.qq_plot}
            filenameStem={`${result.table_name}-nested-qq-plot`}
          />
        </section>
      )}
      <ul>
        {result.checks.map((check) => (
          <li key={check.name}>
            {check.name}: {check.status} — {check.detail}
          </li>
        ))}
      </ul>
    </div>
  );
}
