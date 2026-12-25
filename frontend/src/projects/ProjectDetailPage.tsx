import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import {
  ApiError,
  deleteProject,
  getProject,
  updateProject,
} from "../api/client";
import ProjectCustomEquationsPanel from "../tables/ProjectCustomEquationsPanel";
import ProjectTablesPanel from "../tables/ProjectTablesPanel";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function ProjectDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [saved, setSaved] = useState(false);

  const projectQuery = useQuery({
    queryKey: ["projects", id],
    queryFn: () => getProject(id),
  });

  useEffect(() => {
    if (projectQuery.data) {
      setName(projectQuery.data.name);
      setDescription(projectQuery.data.description);
    }
  }, [projectQuery.data]);

  const saveMutation = useMutation({
    mutationFn: () => updateProject(Number(id), { name, description }),
    onSuccess: async () => {
      setSaved(true);
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => deleteProject(Number(id)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      navigate("/");
    },
  });

  if (projectQuery.isLoading) return <p>Loading project…</p>;
  if (projectQuery.isError) {
    return (
      <div className="stack">
        <p className="error">{errorMessage(projectQuery.error)}</p>
        <Link to="/">Back to projects</Link>
      </div>
    );
  }

  const project = projectQuery.data!;

  return (
    <div className="stack">
      <p>
        <Link to="/">← Back to projects</Link>
      </p>
      <h1>{project.name}</h1>
      <div className="card stack">
        <form
          className="stack"
          onSubmit={(event) => {
            event.preventDefault();
            setSaved(false);
            saveMutation.mutate();
          }}
        >
          <div>
            <label htmlFor="project-name">Name</label>
            <input
              id="project-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={200}
              required
            />
          </div>
          <div>
            <label htmlFor="project-description">Description</label>
            <textarea
              id="project-description"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              rows={3}
              maxLength={5000}
            />
          </div>
          {saveMutation.isError && <p className="error">{errorMessage(saveMutation.error)}</p>}
          {saved && <p className="muted">Saved.</p>}
          <div className="row">
            <button type="submit" disabled={saveMutation.isPending}>
              {saveMutation.isPending ? "Saving…" : "Save changes"}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={deleteMutation.isPending}
              onClick={() => {
                if (window.confirm("Delete this project?")) deleteMutation.mutate();
              }}
            >
              Delete project
            </button>
          </div>
        </form>
      </div>
      <ProjectTablesPanel projectId={project.id} />
      <ProjectCustomEquationsPanel projectId={project.id} />
      <p className="muted">Analyses and graphs arrive in later phases.</p>
    </div>
  );
}
