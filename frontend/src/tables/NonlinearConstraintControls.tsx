import type { NonlinearEquation } from "../api/client";
import {
  nonlinearParameterNames,
  type NonlinearConstraintDraft,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";

function emptyDraft(): NonlinearConstraintDraft {
  return { fixed: false, fixedValue: "", lower: "", upper: "" };
}

export default function NonlinearConstraintControls({
  idPrefix,
  equation,
  drafts,
  onChange,
}: {
  idPrefix: string;
  equation: NonlinearEquation;
  drafts: NonlinearConstraintDrafts;
  onChange: (next: NonlinearConstraintDrafts) => void;
}) {
  const names = nonlinearParameterNames(equation);

  const update = (name: string, patch: Partial<NonlinearConstraintDraft>) => {
    const current = drafts[name] ?? emptyDraft();
    onChange({ ...drafts, [name]: { ...current, ...patch } });
  };

  return (
    <div className="nonlinear-constraints">
      <p className="muted">
        Fixed values and bounds are optional. Leave a bound blank to keep it open.
      </p>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Parameter</th>
              <th>Fixed</th>
              <th>Fixed value</th>
              <th>Lower bound</th>
              <th>Upper bound</th>
            </tr>
          </thead>
          <tbody>
            {names.map((name) => {
              const row = drafts[name] ?? emptyDraft();
              return (
                <tr key={name}>
                  <td>{name}</td>
                  <td>
                    <label className="inline-check">
                      <input
                        id={`${idPrefix}-${name}-fixed`}
                        type="checkbox"
                        checked={row.fixed}
                        onChange={(event) => {
                          const fixed = event.target.checked;
                          update(
                            name,
                            fixed
                              ? { fixed, lower: "", upper: "" }
                              : { fixed, fixedValue: "" },
                          );
                        }}
                      />
                      Fixed
                    </label>
                  </td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      aria-label={`${name} fixed value`}
                      value={row.fixedValue}
                      disabled={!row.fixed}
                      onChange={(event) =>
                        update(name, { fixedValue: event.target.value })
                      }
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      aria-label={`${name} lower bound`}
                      value={row.lower}
                      disabled={row.fixed}
                      onChange={(event) =>
                        update(name, { lower: event.target.value })
                      }
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      aria-label={`${name} upper bound`}
                      value={row.upper}
                      disabled={row.fixed}
                      onChange={(event) =>
                        update(name, { upper: event.target.value })
                      }
                    />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
