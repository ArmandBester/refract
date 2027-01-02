import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { computePowerChiSquare, type PowerChiSquareParams, type PowerChiSquareResult } from "../api/client";
import { errorText } from "../tables/exportParams";

export default function ProjectChiSquarePowerPanel({ projectId }: { projectId: number }) {
  const [effectSize, setEffectSize] = useState("0.3");
  const [df, setDf] = useState("1");
  const [alpha, setAlpha] = useState("0.05");
  const [solveFor, setSolveFor] = useState<"n" | "power">("n");
  const [n, setN] = useState("30");
  const [power, setPower] = useState("0.8");
  const [result, setResult] = useState<PowerChiSquareResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (params: PowerChiSquareParams) => computePowerChiSquare(projectId, params),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
    },
    onError: (err) => setError(errorText(err, "Could not compute.")),
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const params: PowerChiSquareParams = {
      effect_size: Number(effectSize),
      df: Number(df),
      alpha: Number(alpha),
      n: solveFor === "power" ? Number(n) : null,
      power: solveFor === "n" ? Number(power) : null,
    };
    mutation.mutate(params);
  }

  return (
    <div className="card stack">
      <h2>Power and sample size (chi-square)</h2>
      <form className="stack" onSubmit={submit}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="chi-alpha">Alpha</label>
            <input id="chi-alpha" type="number" step="0.001" value={alpha} onChange={(e) => setAlpha(e.target.value)} />
          </div>
          <div>
            <label htmlFor="chi-effect">Effect size (Cohen's w)</label>
            <input id="chi-effect" type="number" step="0.01" value={effectSize} onChange={(e) => setEffectSize(e.target.value)} />
          </div>
          <div>
            <label htmlFor="chi-df">Degrees of freedom</label>
            <input id="chi-df" type="number" step="1" value={df} onChange={(e) => setDf(e.target.value)} />
          </div>
        </div>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="chi-solve">Solve for</label>
            <select id="chi-solve" value={solveFor} onChange={(e) => setSolveFor(e.target.value as "n" | "power")}>
              <option value="n">Sample size</option>
              <option value="power">Power</option>
            </select>
          </div>
          {solveFor === "power" && (
            <div>
              <label htmlFor="chi-n">n</label>
              <input id="chi-n" type="number" step="1" value={n} onChange={(e) => setN(e.target.value)} />
            </div>
          )}
          {solveFor === "n" && (
            <div>
              <label htmlFor="chi-power">Power</label>
              <input id="chi-power" type="number" step="0.01" value={power} onChange={(e) => setPower(e.target.value)} />
            </div>
          )}
        </div>
        <button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? "Computing…" : "Compute"}
        </button>
        {error && <p className="error">{error}</p>}
      </form>
      {result && (
        <div className="stack">
          <p>
            {result.solved_for === "n"
              ? `Required n: ${result.n?.toFixed(2)}`
              : `Power: ${result.power?.toFixed(4)}`}
          </p>
          <p className="muted">
            df: {result.df}, ncp: {result.ncp?.toFixed(4) ?? "—"}, critical: {result.critical_value?.toFixed(4) ?? "—"}
          </p>
          {result.summary && <p>{result.summary}</p>}
          {result.checks.length > 0 && (
            <div className="stack">
              <h3>Assumption checklist</h3>
              <ul>
                {result.checks.map((check, i) => (
                  <li key={i}>
                    <strong>{check.name}</strong> ({check.status}): {check.detail}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
