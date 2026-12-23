import type { RepeatedMeasuresMixedModelResult } from "../api/client";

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
