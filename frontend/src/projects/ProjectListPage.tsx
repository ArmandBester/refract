import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError, createProject, listProjects } from "../api/client";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function ProjectListPage() {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const projectsQuery = useQuery({ queryKey: ["projects"], queryFn: listProjects });
  const createMutation = useMutation({
    mutationFn: () => createProject(name, description),
    onSuccess: async (project) => {
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      navigate(`/projects/${project.id}`);
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="stack">
      <h1>Projects</h1>
      <div className="card stack">
        <h2>New project</h2>
        <form className="stack" onSubmit={onSubmit}>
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
              rows={2}
              maxLength={5000}
            />
          </div>
          {createMutation.isError && (
            <p className="error">{errorMessage(createMutation.error)}</p>
          )}
          <button type="submit" disabled={createMutation.isPending}>
            {createMutation.isPending ? "Creating…" : "Create project"}
          </button>
        </form>
      </div>

      {projectsQuery.isLoading && <p>Loading projects…</p>}
      {projectsQuery.isError && <p className="error">{errorMessage(projectsQuery.error)}</p>}
      {projectsQuery.data && projectsQuery.data.length === 0 && (
        <p className="muted">No projects yet. Create your first one above.</p>
      )}
      {projectsQuery.data?.map((project) => (
        <article className="card project-card" key={project.id}>
          <h2>
            <Link to={`/projects/${project.id}`}>{project.name}</Link>
          </h2>
          {project.description && <p className="muted">{project.description}</p>}
        </article>
      ))}
    </div>
  );
}
