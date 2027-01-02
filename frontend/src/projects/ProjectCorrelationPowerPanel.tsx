import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import {
  computePowerCorrelation,
  type PowerCorrelationParams,
  type PowerCorrelationResult,
} from "../api/client";
import { errorText } from "../tables/exportParams";

export default function ProjectCorrelationPowerPanel({ projectId }: { projectId: number }) {
  const [alternative, setAlternative] = useState<PowerCorrelationParams["alternative"]>("two_sided");
  const [alpha, setAlpha] = useState("0.05");
  const [effectSize, setEffectSize] = useState("0.3");
  const [solveFor, setSolveFor] = useState<"n" | "power">("n");
  const [n, setN] = useState("30");
  const [power, setPower] = useState("0.8");
  const [result, setResult] = useState<PowerCorrelationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (params: PowerCorrelationParams) => computePowerCorrelation(projectId, params),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
    },
    onError: (err) => setError(errorText(err, "Could not compute.")),
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const params: PowerCorrelationParams = {
      effect_size: Number(effectSize),
      alternative,
      alpha: Number(alpha),
      n: solveFor === "power" ? Number(n) : null,
      power: solveFor === "n" ? Number(power) : null,
    };
    mutation.mutate(params);
  }

  return (
    <div className="card stack">
      <h2>Power and sample size (correlation)</h2>
      <form className="stack" onSubmit={submit}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="corr-alternative">Alternative</label>
            <select
              id="corr-alternative"
              value={alternative}
              onChange={(e) => setAlternative(e.target.value as PowerCorrelationParams["alternative"])}
            >
              <option value="two_sided">Two sided</option>
              <option value="greater">Greater</option>
              <option value="less">Less</option>
            </select>
          </div>
          <div>
            <label htmlFor="corr-alpha">Alpha</label>
            <input id="corr-alpha" type="number" step="0.001" value={alpha} onChange={(e) => setAlpha(e.target.value)} />
          </div>
          <div>
            <label htmlFor="corr-effect">Effect size (r)</label>
            <input id="corr-effect" type="number" step="0.01" value={effectSize} onChange={(e) => setEffectSize(e.target.value)} />
          </div>
        </div>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="corr-solve">Solve for</label>
            <select id="corr-solve" value={solveFor} onChange={(e) => setSolveFor(e.target.value as "n" | "power")}>
              <option value="n">Sample size</option>
              <option value="power">Power</option>
            </select>
          </div>
          {solveFor === "power" && (
            <div>
              <label htmlFor="corr-n">n</label>
              <input id="corr-n" type="number" step="1" value={n} onChange={(e) => setN(e.target.value)} />
            </div>
          )}
          {solveFor === "n" && (
            <div>
              <label htmlFor="corr-power">Power</label>
              <input id="corr-power" type="number" step="0.01" value={power} onChange={(e) => setPower(e.target.value)} />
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
            critical r: {result.critical_value?.toFixed(4) ?? "—"}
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
