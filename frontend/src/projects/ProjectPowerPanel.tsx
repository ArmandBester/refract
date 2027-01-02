import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { computePowerTTest, type PowerTTestParams, type PowerTTestResult } from "../api/client";
import { errorText } from "../tables/exportParams";

export default function ProjectPowerPanel({ projectId }: { projectId: number }) {
  const [testType, setTestType] = useState<PowerTTestParams["test_type"]>("two_sample");
  const [alternative, setAlternative] = useState<PowerTTestParams["alternative"]>("two_sided");
  const [alpha, setAlpha] = useState("0.05");
  const [effectSize, setEffectSize] = useState("0.5");
  const [solveFor, setSolveFor] = useState<"n" | "power">("n");
  const [n, setN] = useState("30");
  const [power, setPower] = useState("0.8");
  const [strict, setStrict] = useState(false);
  const [result, setResult] = useState<PowerTTestResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (params: PowerTTestParams) => computePowerTTest(projectId, params),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
    },
    onError: (err) => setError(errorText(err, "Could not compute.")),
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const params: PowerTTestParams = {
      test_type: testType,
      alternative,
      alpha: Number(alpha),
      effect_size: Number(effectSize),
      n: solveFor === "power" ? Number(n) : null,
      power: solveFor === "n" ? Number(power) : null,
      strict,
    };
    mutation.mutate(params);
  }

  return (
    <div className="card stack">
      <h2>Power and sample size (t test)</h2>
      <form className="stack" onSubmit={submit}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="power-test-type">Test type</label>
            <select id="power-test-type" value={testType} onChange={(e) => setTestType(e.target.value as PowerTTestParams["test_type"])}>
              <option value="one_sample">One sample</option>
              <option value="paired">Paired</option>
              <option value="two_sample">Two sample</option>
            </select>
          </div>
          <div>
            <label htmlFor="power-alternative">Alternative</label>
            <select id="power-alternative" value={alternative} onChange={(e) => setAlternative(e.target.value as PowerTTestParams["alternative"])}>
              <option value="two_sided">Two sided</option>
              <option value="greater">Greater</option>
              <option value="less">Less</option>
            </select>
          </div>
          <div>
            <label htmlFor="power-alpha">Alpha</label>
            <input id="power-alpha" type="number" step="0.001" value={alpha} onChange={(e) => setAlpha(e.target.value)} />
          </div>
          <div>
            <label htmlFor="power-effect">Effect size (Cohen's d)</label>
            <input id="power-effect" type="number" step="0.01" value={effectSize} onChange={(e) => setEffectSize(e.target.value)} />
          </div>
        </div>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="power-solve">Solve for</label>
            <select id="power-solve" value={solveFor} onChange={(e) => setSolveFor(e.target.value as "n" | "power")}>
              <option value="n">Sample size</option>
              <option value="power">Power</option>
            </select>
          </div>
          {solveFor === "power" && (
            <div>
              <label htmlFor="power-n">n (per group)</label>
              <input id="power-n" type="number" step="1" value={n} onChange={(e) => setN(e.target.value)} />
            </div>
          )}
          {solveFor === "n" && (
            <div>
              <label htmlFor="power-power">Power</label>
              <input id="power-power" type="number" step="0.01" value={power} onChange={(e) => setPower(e.target.value)} />
            </div>
          )}
          <div>
            <label>
              <input type="checkbox" checked={strict} onChange={(e) => setStrict(e.target.checked)} /> Strict two-sided
            </label>
          </div>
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
            df: {result.df?.toFixed(2) ?? "—"}, ncp: {result.ncp?.toFixed(4) ?? "—"}, critical: {result.critical_value?.toFixed(4) ?? "—"}
          </p>
          {result.notes.map((note, i) => (
            <p key={i} className="muted">{note}</p>
          ))}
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
