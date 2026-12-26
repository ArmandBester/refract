import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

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
  const [selectedId, setSelectedId] = useState("");
  const selectId = `${idPrefix}-saved-equation`;
  const placeholder = equationsQuery.isLoading
    ? "Loading…"
    : equationsQuery.isError
      ? "Unavailable"
      : equations.length === 0
        ? "No saved equations"
        : "Select saved…";

  return (
    <div>
      <label htmlFor={selectId}>Saved equation</label>
      <select
        id={selectId}
        value={selectedId}
        disabled={equationsQuery.isLoading || equationsQuery.isError || equations.length === 0}
        onChange={(event) => {
          setSelectedId(event.target.value);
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
