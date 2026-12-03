import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppLayout } from "@/components/layout/app-layout";
import { Skeleton } from "@/components/ui/skeleton";

const Dashboard = lazy(() => import("@/pages/dashboard"));
const Projects = lazy(() => import("@/pages/projects"));
const ProjectDetail = lazy(() => import("@/pages/project-detail"));
const Board = lazy(() => import("@/pages/board"));
const Agents = lazy(() => import("@/pages/agents"));
const CalendarPage = lazy(() => import("@/pages/calendar"));
const Reports = lazy(() => import("@/pages/reports"));
const Audit = lazy(() => import("@/pages/audit"));

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<div className="p-8"><Skeleton className="h-64" /></div>}>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<Dashboard />} />
            <Route path="proyectos" element={<Projects />} />
            <Route path="proyectos/:id" element={<ProjectDetail />} />
            <Route path="tablero" element={<Board />} />
            <Route path="agentes" element={<Agents />} />
            <Route path="calendario" element={<CalendarPage />} />
            <Route path="reportes" element={<Reports />} />
            <Route path="bitacora" element={<Audit />} />
            <Route path="*" element={<div className="py-20 text-center text-sm text-muted-foreground">Página no encontrada.</div>} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
