import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError, createProject, importProjectBundle, listProjects } from "../api/client";
import type { Project, ProjectBundleValidationResult } from "../api/client";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function ProjectListPage() {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [bundleError, setBundleError] = useState<string | null>(null);
  const [bundlePending, setBundlePending] = useState(false);
  const [bundleFile, setBundleFile] = useState<File | null>(null);
  const [bundleReport, setBundleReport] = useState<string | null>(null);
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

  const readFileAsBase64 = async (file: File): Promise<string> =>
    new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const result = reader.result as string;
        const comma = result.indexOf(",");
        resolve(comma >= 0 ? result.slice(comma + 1) : result);
      };
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(file);
    });

  const onCheckBundle = async () => {
    if (!bundleFile) return;
    setBundleError(null);
    setBundleReport(null);
    setBundlePending(true);
    try {
      const contentBase64 = await readFileAsBase64(bundleFile);
      const result = (await importProjectBundle(contentBase64, true)) as ProjectBundleValidationResult;
      setBundleReport(
        `Valid bundle: ${result.project_name} (${result.table_count} tables, ${result.equation_count} equations, ${result.analysis_count} analyses, ${result.layout_count} layouts)`,
      );
    } catch (error) {
      setBundleError(errorMessage(error));
    } finally {
      setBundlePending(false);
    }
  };

  const onImportBundle = async () => {
    if (!bundleFile) return;
    setBundleError(null);
    setBundlePending(true);
    try {
      const contentBase64 = await readFileAsBase64(bundleFile);
      const imported = (await importProjectBundle(contentBase64)) as Project;
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      navigate(`/projects/${imported.id}`);
    } catch (error) {
      setBundleError(errorMessage(error));
    } finally {
      setBundlePending(false);
    }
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

      <div className="card stack">
        <h2>Import bundle</h2>
        <input
          type="file"
          accept=".zip,application/zip"
          disabled={bundlePending}
          onChange={(event) => setBundleFile(event.target.files?.[0] ?? null)}
        />
        <div className="row">
          <button type="button" className="secondary" disabled={bundlePending || !bundleFile} onClick={() => void onCheckBundle()}>
            {bundlePending ? "Checking…" : "Check bundle"}
          </button>
          <button type="button" disabled={bundlePending || !bundleFile} onClick={() => void onImportBundle()}>
            {bundlePending ? "Importing…" : "Import bundle"}
          </button>
        </div>
        {bundleReport && <p className="muted">{bundleReport}</p>}
        {bundlePending && <p className="muted">Working…</p>}
        {bundleError && <p className="error">{bundleError}</p>}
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
