import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { computePowerAnova, type PowerAnovaParams, type PowerAnovaResult } from "../api/client";
import { errorText } from "../tables/exportParams";

export default function ProjectAnovaPowerPanel({ projectId }: { projectId: number }) {
  const [groups, setGroups] = useState("3");
  const [effectSize, setEffectSize] = useState("0.5");
  const [alpha, setAlpha] = useState("0.05");
  const [solveFor, setSolveFor] = useState<"n" | "power">("n");
  const [n, setN] = useState("20");
  const [power, setPower] = useState("0.8");
  const [result, setResult] = useState<PowerAnovaResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (params: PowerAnovaParams) => computePowerAnova(projectId, params),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
    },
    onError: (err) => setError(errorText(err, "Could not compute.")),
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const params: PowerAnovaParams = {
      groups: Number(groups),
      effect_size: Number(effectSize),
      alpha: Number(alpha),
      n: solveFor === "power" ? Number(n) : null,
      power: solveFor === "n" ? Number(power) : null,
    };
    mutation.mutate(params);
  }

  return (
    <div className="card stack">
      <h2>Power and sample size (ANOVA)</h2>
      <form className="stack" onSubmit={submit}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="anova-groups">Groups</label>
            <input id="anova-groups" type="number" step="1" value={groups} onChange={(e) => setGroups(e.target.value)} />
          </div>
          <div>
            <label htmlFor="anova-effect">Effect size (Cohen's f)</label>
            <input id="anova-effect" type="number" step="0.01" value={effectSize} onChange={(e) => setEffectSize(e.target.value)} />
          </div>
          <div>
            <label htmlFor="anova-alpha">Alpha</label>
            <input id="anova-alpha" type="number" step="0.001" value={alpha} onChange={(e) => setAlpha(e.target.value)} />
          </div>
        </div>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="anova-solve">Solve for</label>
            <select id="anova-solve" value={solveFor} onChange={(e) => setSolveFor(e.target.value as "n" | "power")}>
              <option value="n">Sample size</option>
              <option value="power">Power</option>
            </select>
          </div>
          {solveFor === "power" && (
            <div>
              <label htmlFor="anova-n">n (per group)</label>
              <input id="anova-n" type="number" step="1" value={n} onChange={(e) => setN(e.target.value)} />
            </div>
          )}
          {solveFor === "n" && (
            <div>
              <label htmlFor="anova-power">Power</label>
              <input id="anova-power" type="number" step="0.01" value={power} onChange={(e) => setPower(e.target.value)} />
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
              ? `Required n per group: ${result.n?.toFixed(2)}`
              : `Power: ${result.power?.toFixed(4)}`}
          </p>
          <p className="muted">
            df between: {result.df_between?.toFixed(2) ?? "—"}, df within: {result.df_within?.toFixed(2) ?? "—"}, ncp: {result.ncp?.toFixed(4) ?? "—"}, critical: {result.critical_value?.toFixed(4) ?? "—"}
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
