import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";

import { getMe, logout } from "./api/client";
import { LoginPage, RegisterPage } from "./auth/AuthPages";
import ProjectDetailPage from "./projects/ProjectDetailPage";
import ProjectListPage from "./projects/ProjectListPage";
import TablePage from "./tables/TablePage";

function AuthenticatedRoutes({ mode }: { mode: "single_user" | "multi_user" }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    await queryClient.invalidateQueries();
    navigate("/login");
  };

  return (
    <div>
      {mode === "multi_user" && (
        <div className="row">
          <span className="muted">Signed in</span>
          <button className="secondary" onClick={handleLogout}>
            Log out
          </button>
        </div>
      )}
      <Routes>
        <Route path="/" element={<ProjectListPage />} />
        <Route path="/projects/:id" element={<ProjectDetailPage />} />
        <Route path="/tables/:id" element={<TablePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}

export default function App() {
  const meQuery = useQuery({ queryKey: ["me"], queryFn: getMe, retry: false });

  if (meQuery.isLoading) {
    return <p>Loading…</p>;
  }

  if (meQuery.isError) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return <AuthenticatedRoutes mode={meQuery.data!.mode} />;
}
