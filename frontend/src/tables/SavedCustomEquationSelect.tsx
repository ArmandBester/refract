import { useQuery } from "@tanstack/react-query";

import { listSavedCustomEquations, type SavedCustomEquation } from "../api/client";

export default function SavedCustomEquationSelect({
  projectId,
  idPrefix,
  onSelect,
}: {
  projectId: number;
  idPrefix: string;
  onSelect: (equation: SavedCustomEquation) => void;
}) {
  const equationsQuery = useQuery({
    queryKey: ["saved-custom-equations", projectId],
    queryFn: () => listSavedCustomEquations(projectId),
  });
  const equations = equationsQuery.data ?? [];
  const selectId = `${idPrefix}-saved-equation`;
  const placeholder = equationsQuery.isLoading
    ? "Loading saved equations…"
    : equationsQuery.isError
      ? "Saved equations unavailable"
      : equations.length === 0
        ? "No saved equations in this project"
        : "Choose a saved equation";

  return (
    <div>
      <label htmlFor={selectId}>Saved equation</label>
      <select
        id={selectId}
        value=""
        disabled={equationsQuery.isLoading || equationsQuery.isError || equations.length === 0}
        onChange={(event) => {
          const selected = equations.find(
            (equation) => String(equation.id) === event.target.value,
          );
          if (selected) onSelect(selected);
        }}
      >
        <option value="">{placeholder}</option>
        {equations.map((equation) => (
          <option key={equation.id} value={equation.id}>
            {equation.name} — Y = {equation.expression}
          </option>
        ))}
      </select>
      {equationsQuery.isError && (
        <p className="error">Saved equations could not be loaded.</p>
      )}
    </div>
  );
}
