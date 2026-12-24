import type { RepeatedMeasuresMixedModelResult } from "../api/client";
import AnalysisFigureExportControls from "./AnalysisFigureExportControls";
import AnalysisTableExportButton from "./AnalysisTableExportButton";
import PlotlyChart from "./PlotlyChart";

export default function RepeatedMeasuresMixedModelResultView({
  result,
}: {
  result: RepeatedMeasuresMixedModelResult;
}) {
  const lrt = result.likelihood_ratio;
  return (
    <div className="analysis-result">
      <p>{result.summary}</p>
      <p>
        Likelihood-ratio: {lrt.statistic?.toFixed(4) ?? "NA"}, df {lrt.df ?? "NA"}, p{" "}
        {lrt.p_value?.toFixed(4) ?? "NA"}
      </p>
      <p>
        Subject variance: {result.subject_variance?.toFixed(4) ?? "NA"}; residual variance:{" "}
        {result.residual_variance?.toFixed(4) ?? "NA"}
      </p>
      <p>
        Observations: {result.rows.observations}, subjects: {result.rows.subjects}, missing:{" "}
        {result.rows.missing_cells}
      </p>
      <section>
        <h4>Residuals</h4>
        <table>
          <thead>
            <tr>
              <th>Subject</th>
              <th>Condition</th>
              <th>Residual</th>
              <th>Conditional residual</th>
            </tr>
          </thead>
          <tbody>
            {result.residuals.map((item, index) => (
              <tr key={`${item.subject}-${item.condition}-${index}`}>
                <td>{item.subject}</td>
                <td>{item.condition}</td>
                <td>{item.residual?.toFixed(4) ?? "NA"}</td>
                <td>{item.conditional_residual?.toFixed(4) ?? "NA"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <AnalysisTableExportButton
          filenameStem={`${result.table_name}-mixed-model-residuals`}
          columns={["Subject", "Condition", "Residual", "Conditional residual"]}
          rows={result.residuals.map((item) => [
            item.subject,
            item.condition,
            item.residual,
            item.conditional_residual,
          ])}
        />
      </section>
      {result.residual_plot && (
        <section>
          <h4>Residual plot</h4>
          <PlotlyChart figure={result.residual_plot} />
          <AnalysisFigureExportControls
            figure={result.residual_plot}
            filenameStem={`${result.table_name}-mixed-model-residual-plot`}
          />
        </section>
      )}
      <section>
        <h4>Residual checks</h4>
        <p>
          Normality: {result.residual_normality.p_value?.toFixed(4) ?? "NA"}; variance by
          condition: {result.residual_homogeneity.p_value?.toFixed(4) ?? "NA"}
        </p>
      </section>
      <section>
        <h4>Missing data patterns</h4>
        <p>
          Missing by subject: {result.missingness_by_subject.join(", ")}; missing by
          condition: {result.missingness_by_condition.join(", ")}
        </p>
        <table>
          <thead>
            <tr>
              <th>Missing conditions</th>
              <th>Subjects</th>
            </tr>
          </thead>
          <tbody>
            {result.missingness_patterns.map((item, index) => (
              <tr key={index}>
                <td>{item.missing_conditions.join(", ") || "None"}</td>
                <td>{item.subjects}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h4>Subject random effects (BLUPs)</h4>
        <table>
          <thead>
            <tr>
              <th>Subject</th>
              <th>Random effect</th>
            </tr>
          </thead>
          <tbody>
            {result.subject_random_effects.map((item) => (
              <tr key={item.subject}>
                <td>{item.subject}</td>
                <td>{item.random_effect?.toFixed(4) ?? "NA"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h4>Influence checks</h4>
        <table>
          <thead>
            <tr>
              <th>Subject</th>
              <th>Cook's distance</th>
              <th>Max |standard residual|</th>
              <th>Flag</th>
            </tr>
          </thead>
          <tbody>
            {result.influence.map((item) => (
              <tr key={item.subject}>
                <td>{item.subject}</td>
                <td>{item.cook_distance?.toFixed(4) ?? "NA"}</td>
                <td>{item.max_abs_residual?.toFixed(4) ?? "NA"}</td>
                <td>{item.flagged ? "Check" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <AnalysisTableExportButton
          filenameStem={`${result.table_name}-mixed-model-influence`}
          columns={["Subject", "Cook's distance", "Max |standard residual|", "Flag"]}
          rows={result.influence.map((item) => [
            item.subject,
            item.cook_distance,
            item.max_abs_residual,
            item.flagged ? "Check" : "",
          ])}
        />
      </section>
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
