import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlarmClock, ArrowRight, CheckCircle2, CircleDashed, FolderKanban, History } from "lucide-react";
import { api } from "@/lib/api";
import { STATUS_COLOR, STATUS_LABEL } from "@/lib/constants";
import { fmtDateTime, relative } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingGrid, PageHeader, StatCard, StatusBadge } from "@/components/shared";
import { AgentPipeline } from "@/pages/agents";
import type { Status } from "@/lib/types";

const tooltipStyle = { borderRadius: 8, border: "1px solid var(--border)", background: "var(--popover)", color: "var(--popover-foreground)", fontSize: 12 };

export default function Dashboard() {
  const nav = useNavigate();
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<any>("/api/dashboard") });
  if (q.isLoading) return <><PageHeader title="Dashboard" /><LoadingGrid /></>;
  if (q.error) return <><PageHeader title="Dashboard" /><ErrorState error={q.error} onRetry={() => q.refetch()} /></>;
  const d = q.data;
  const pie = d.tasks_by_status.filter((x: any) => x.count > 0);
  const totalTasks = d.tasks_by_status.reduce((a: number, b: any) => a + b.count, 0);
  return (
    <>
      <PageHeader title="Dashboard" description="Estado actual de proyectos y tareas, calculado en vivo desde la base de datos."
        actions={<Button asChild><Link to="/proyectos?nuevo=1"><FolderKanban /> Nuevo proyecto</Link></Button>} />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Proyectos activos" value={d.projects_active} hint={`${d.projects_total} en total`} icon={FolderKanban} tone="blue" />
        <StatCard label="Tareas pendientes" value={d.tasks_pending} hint={`${d.tasks_in_progress} en progreso o revisión`} icon={CircleDashed} tone="violet" />
        <StatCard label="Tareas completadas" value={d.tasks_completed} icon={CheckCircle2} tone="green" />
        <StatCard label="Tareas atrasadas" value={d.tasks_overdue} hint={d.tasks_blocked ? `${d.tasks_blocked} bloqueadas` : "Fecha límite vencida y sin cerrar"} icon={AlarmClock} tone="red" />
      </div>

      <Card className="mt-6"><CardContent className="p-5"><AgentPipeline compact /></CardContent></Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader><CardTitle>Actividad de los últimos 14 días</CardTitle><CardDescription>Cambios de estado registrados por personas y tareas completadas.</CardDescription></CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={d.activity_by_day.map((x: any) => ({ ...x, label: x.day.slice(5) }))} margin={{ left: -20, right: 8 }}>
                <defs>
                  <linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#3b82f6" stopOpacity={0.35} /><stop offset="100%" stopColor="#3b82f6" stopOpacity={0} /></linearGradient>
                  <linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#10b981" stopOpacity={0.35} /><stop offset="100%" stopColor="#10b981" stopOpacity={0} /></linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} />
                <Area type="monotone" dataKey="changes" name="Cambios de estado" stroke="#3b82f6" fill="url(#g1)" strokeWidth={2} />
                <Area type="monotone" dataKey="completed" name="Completadas" stroke="#10b981" fill="url(#g2)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Tareas por estado</CardTitle><CardDescription>{totalTasks} tareas registradas</CardDescription></CardHeader>
          <CardContent className="h-64">
            {pie.length === 0 ? <EmptyState title="Sin tareas aún" /> : (
              <div className="flex h-full items-center gap-4">
                <ResponsiveContainer width="55%" height="100%">
                  <PieChart><Pie data={pie} dataKey="count" nameKey="status" innerRadius="58%" outerRadius="90%" paddingAngle={2} stroke="none">
                    {pie.map((x: any) => <Cell key={x.status} fill={STATUS_COLOR[x.status as Status]} />)}
                  </Pie><Tooltip contentStyle={tooltipStyle} formatter={(v: any, n: any) => [v, STATUS_LABEL[n as Status]]} /></PieChart>
                </ResponsiveContainer>
                <ul className="space-y-1.5 text-xs">{pie.map((x: any) => <li key={x.status} className="flex items-center gap-2"><span className="size-2 rounded-full" style={{ background: STATUS_COLOR[x.status as Status] }} />{STATUS_LABEL[x.status as Status]} <b className="ml-auto pl-3 tabular-nums">{x.count}</b></li>)}</ul>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader className="flex-row items-center justify-between"><div><CardTitle>Próximas fechas límite</CardTitle><CardDescription>Tareas abiertas por vencer</CardDescription></div></CardHeader>
          <CardContent className="space-y-1">
            {d.upcoming.length === 0 && <p className="py-6 text-center text-xs text-muted-foreground">No hay fechas próximas.</p>}
            {d.upcoming.map((t: any) => (
              <button key={t.id} onClick={() => nav(`/tablero?tarea=${t.id}`)} className="flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left hover:bg-accent">
                <div className="min-w-0 flex-1"><p className="truncate text-sm">{t.title}</p><p className="text-xs text-muted-foreground">{t.project ?? "Sin proyecto"} · {t.owner ?? "sin responsable"}</p></div>
                <span className="text-xs font-medium text-muted-foreground">{relative(t.due_at_utc)}</span>
              </button>
            ))}
            {d.overdue.length > 0 && <p className="px-2 pt-3 text-xs font-medium text-destructive">Atrasadas</p>}
            {d.overdue.map((t: any) => (
              <button key={t.id} onClick={() => nav(`/tablero?tarea=${t.id}`)} className="flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left hover:bg-accent">
                <div className="min-w-0 flex-1"><p className="truncate text-sm">{t.title}</p><p className="text-xs text-muted-foreground">{t.project ?? "Sin proyecto"}</p></div>
                <span className="text-xs font-medium text-destructive">{relative(t.due_at_utc)}</span>
              </button>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Cobertura de fichas por proyecto</CardTitle><CardDescription>Campos obligatorios completos (última versión)</CardDescription></CardHeader>
          <CardContent className="h-72">
            {d.coverage_by_project.length === 0 ? <EmptyState title="Sin fichas generadas" description="Procese un proyecto con los agentes." /> : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={d.coverage_by_project} layout="vertical" margin={{ left: 10, right: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} unit="%" />
                  <YAxis type="category" dataKey="project" width={90} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} formatter={(v: any) => [`${v} %`, "Cobertura"]} />
                  <Bar dataKey="coverage" radius={[0, 6, 6, 0]} fill="#3b82f6" barSize={14} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex-row items-center justify-between"><div><CardTitle>Actividad reciente</CardTitle><CardDescription>Historial de auditoría</CardDescription></div><Button variant="ghost" size="sm" asChild><Link to="/bitacora">Bitácora <ArrowRight /></Link></Button></CardHeader>
          <CardContent>
            {d.activity.length === 0 && <EmptyState icon={History} title="Sin actividad" />}
            <ul className="space-y-3">
              {d.activity.slice(0, 8).map((a: any, i: number) => (
                <li key={i} className="flex gap-3 text-sm">
                  <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-primary" />
                  <div className="min-w-0"><p className="truncate"><b className="font-medium">{a.by}</b> {a.from ? "movió" : "creó"} «{a.task}»</p>
                    <div className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">{a.from && <><StatusBadge status={a.from} className="py-0" />→</>}<StatusBadge status={a.to} className="py-0" /><span>· {fmtDateTime(a.at)}</span></div></div>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
