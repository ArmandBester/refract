import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  createSavedCustomEquation,
  deleteSavedCustomEquation,
  listSavedCustomEquations,
  updateSavedCustomEquation,
  type SavedCustomEquation,
} from "../api/client";
import { customParameterNamesFromDraft } from "./xyCustomEquation";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function ProjectCustomEquationsPanel({
  projectId,
}: {
  projectId: number;
}) {
  const queryClient = useQueryClient();
  const queryKey = ["saved-custom-equations", projectId];
  const equationsQuery = useQuery({
    queryKey,
    queryFn: () => listSavedCustomEquations(projectId),
  });
  const [name, setName] = useState("");
  const [expression, setExpression] = useState("");
  const [parametersDraft, setParametersDraft] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resetForm = () => {
    setEditingId(null);
    setName("");
    setExpression("");
    setParametersDraft("");
    setFormError(null);
  };

  const saveMutation = useMutation({
    mutationFn: (payload: {
      name: string;
      expression: string;
      parameters: string[];
    }) =>
      editingId === null
        ? createSavedCustomEquation(projectId, payload)
        : updateSavedCustomEquation(editingId, payload),
    onSuccess: async () => {
      resetForm();
      await queryClient.invalidateQueries({ queryKey });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteSavedCustomEquation(id),
    onSuccess: async () => {
      if (editingId !== null) resetForm();
      await queryClient.invalidateQueries({ queryKey });
    },
  });

  const startEdit = (equation: SavedCustomEquation) => {
    setEditingId(equation.id);
    setName(equation.name);
    setExpression(equation.expression);
    setParametersDraft(equation.parameters.join(", "));
    setFormError(null);
    saveMutation.reset();
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const cleanedName = name.trim();
    const cleanedExpression = expression.trim();
    const parameters = customParameterNamesFromDraft(parametersDraft);
    if (cleanedName === "") {
      setFormError("Enter a name for the saved equation.");
      return;
    }
    if (cleanedExpression === "") {
      setFormError("Enter an expression for the saved equation.");
      return;
    }
    if (parameters.length === 0) {
      setFormError("Enter at least one parameter name for the saved equation.");
      return;
    }
    setFormError(null);
    saveMutation.mutate({
      name: cleanedName,
      expression: cleanedExpression,
      parameters,
    });
  };

  return (
    <div className="card stack">
      <h2>Saved custom equations</h2>
      <p className="muted">
        Save reusable custom equations for this project. Nonlinear regression, XY
        graphs, model comparison, and parameter comparison can copy a saved
        equation into the form. Initial values, fixed values, bounds, and shared
        parameters stay in the form because they depend on the analysis.
      </p>
      {equationsQuery.isLoading && (
        <p className="muted">Loading saved equations…</p>
      )}
      {equationsQuery.isError && (
        <p className="error">{errorMessage(equationsQuery.error)}</p>
      )}
      {equationsQuery.data?.length === 0 && (
        <p className="muted">No saved custom equations yet.</p>
      )}
      {equationsQuery.data?.map((equation) => (
        <div className="row table-list-row" key={equation.id}>
          <span>
            <strong>{equation.name}</strong>{" "}
            <span className="muted">
              Y = {equation.expression} · parameters:{" "}
              {equation.parameters.join(", ")}
            </span>
          </span>
          <div className="row">
            <button
              type="button"
              className="secondary"
              onClick={() => startEdit(equation)}
            >
              Edit
            </button>
            <button
              type="button"
              className="secondary"
              disabled={deleteMutation.isPending}
              onClick={() => {
                if (window.confirm(`Delete saved equation "${equation.name}"?`)) {
                  deleteMutation.mutate(equation.id);
                }
              }}
            >
              Delete
            </button>
          </div>
        </div>
      ))}
      {deleteMutation.isError && (
        <p className="error">{errorMessage(deleteMutation.error)}</p>
      )}

      <form className="stack" onSubmit={onSubmit}>
        <h3>{editingId === null ? "New saved equation" : "Edit saved equation"}</h3>
        <div className="table-form-row">
          <div>
            <label htmlFor="saved-equation-name">Name</label>
            <input
              id="saved-equation-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={120}
              required
            />
          </div>
          <div>
            <label htmlFor="saved-equation-expression">Expression (Y =)</label>
            <input
              id="saved-equation-expression"
              type="text"
              placeholder="a + b * X"
              value={expression}
              onChange={(event) => setExpression(event.target.value)}
              required
            />
          </div>
          <div>
            <label htmlFor="saved-equation-parameters">
              Parameters (comma separated)
            </label>
            <input
              id="saved-equation-parameters"
              type="text"
              placeholder="a, b"
              value={parametersDraft}
              onChange={(event) => setParametersDraft(event.target.value)}
              required
            />
          </div>
        </div>
        {formError && <p className="error">{formError}</p>}
        {saveMutation.isError && (
          <p className="error">{errorMessage(saveMutation.error)}</p>
        )}
        <div className="row">
          <button type="submit" disabled={saveMutation.isPending}>
            {saveMutation.isPending
              ? "Saving…"
              : editingId === null
                ? "Save equation"
                : "Update equation"}
          </button>
          {editingId !== null && (
            <button type="button" className="secondary" onClick={resetForm}>
              Cancel
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
