import type { NonlinearEquation } from "../api/client";
import {
  emptyNonlinearConstraintDraft,
  nonlinearParameterNames,
  type NonlinearConstraintDraft,
  type NonlinearConstraintDrafts,
} from "./nonlinearEquations";

export default function NonlinearConstraintControls({
  idPrefix,
  equation,
  drafts,
  onChange,
  sharedParameters,
  onSharedChange,
  initialValues,
  onInitialChange,
  parameterNames,
}: {
  idPrefix: string;
  equation: NonlinearEquation;
  drafts: NonlinearConstraintDrafts;
  onChange: (next: NonlinearConstraintDrafts) => void;
  sharedParameters?: string[];
  onSharedChange?: (next: string[]) => void;
  initialValues?: Record<string, string>;
  onInitialChange?: (next: Record<string, string>) => void;
  parameterNames?: string[];
}) {
  const names = parameterNames ?? nonlinearParameterNames(equation);
  const shared = sharedParameters ?? [];
  const optionalFields = onInitialChange
    ? "Fixed values, initial values, and bounds"
    : "Fixed values and bounds";

  const update = (name: string, patch: Partial<NonlinearConstraintDraft>) => {
    const current = drafts[name] ?? emptyNonlinearConstraintDraft();
    onChange({ ...drafts, [name]: { ...current, ...patch } });
  };

  const toggleShared = (name: string, checked: boolean) => {
    if (!onSharedChange) return;
    onSharedChange(
      checked ? [...shared, name] : shared.filter((item) => item !== name),
    );
  };

  return (
    <div className="nonlinear-constraints">
      <p className="muted">
        {optionalFields} are optional. Leave a bound blank to keep it open.
        {onSharedChange &&
          " Shared parameters use one value for every Y column."}
      </p>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Parameter</th>
              {onSharedChange && <th>Shared</th>}
              {onInitialChange && <th>Initial value</th>}
              <th>Fixed</th>
              <th>Fixed value</th>
              <th>Lower bound</th>
              <th>Upper bound</th>
            </tr>
          </thead>
          <tbody>
            {names.map((name) => {
              const row = drafts[name] ?? emptyNonlinearConstraintDraft();
              return (
                <tr key={name}>
                  <td>{name}</td>
                  {onSharedChange && (
                    <td>
                      <label className="inline-check">
                        <input
                          id={`${idPrefix}-${name}-shared`}
                          type="checkbox"
                          checked={shared.includes(name)}
                          disabled={row.fixed}
                          onChange={(event) =>
                            toggleShared(name, event.target.checked)
                          }
                        />
                        Shared
                      </label>
                    </td>
                  )}
                  {onInitialChange && (
                    <td>
                      <input
                        id={`${idPrefix}-${name}-initial`}
                        type="number"
                        step="any"
                        aria-label={`${name} initial value`}
                        value={initialValues?.[name] ?? ""}
                        disabled={row.fixed}
                        onChange={(event) =>
                          onInitialChange({
                            ...initialValues,
                            [name]: event.target.value,
                          })
                        }
                      />
                    </td>
                  )}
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
                          if (fixed && shared.includes(name)) {
                            toggleShared(name, false);
                          }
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
