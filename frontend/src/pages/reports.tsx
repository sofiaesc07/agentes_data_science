import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download, Gauge, Plus } from "lucide-react";
import { api, withAccess } from "@/lib/api";
import { AGENT_META, KIND_LABEL, STATUS_COLOR, STATUS_LABEL } from "@/lib/constants";
import type { Status } from "@/lib/types";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, Field, LoadingGrid, PageHeader, StatCard } from "@/components/shared";
import { useInvalidateAll } from "@/components/task-dialogs";

const tooltipStyle = { borderRadius: 8, border: "1px solid var(--border)", background: "var(--popover)", color: "var(--popover-foreground)", fontSize: 12 };
const METRIC_LABEL: Record<string, string> = { tiempo_horas: "Tiempo hasta ficha aprobada (h)", rondas_aclaracion: "Rondas de aclaración", cobertura_pct: "Cobertura de obligatorios v1 (%)", recordatorios: "Pendientes con recordatorio (%)", pendientes_sin_seguimiento: "Pendientes sin seguimiento (n)" };
const n = (v: any, d = 1) => (v == null ? "—" : Number(v).toFixed(d));

function MeasurementDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const inv = useInvalidateAll();
  const [f, setF] = useState({ case_id: "", metric: "tiempo_horas", value: "", person: "", source_evidence: "", notes: "", is_real_data: false });
  const m = useMutation({ mutationFn: () => api.post("/api/impact/measurements", { ...f, value: Number(f.value) }), onSuccess: () => { toast.success("Medición de línea base registrada"); inv(); onOpenChange(false); }, onError: (e: Error) => toast.error(e.message) });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent><DialogHeader><DialogTitle>Registrar línea base (proceso manual)</DialogTitle><DialogDescription>Solo cuenta si se marca como medición real y tiene evidencia. El lado «sistema» se calcula solo desde la base.</DialogDescription></DialogHeader>
        <div className="grid gap-3">
          <div className="grid grid-cols-2 gap-3"><Field label="ID de caso *"><Input value={f.case_id} onChange={(e) => setF({ ...f, case_id: e.target.value })} placeholder="SOL-01" /></Field><Field label="Valor *"><Input type="number" step="0.25" value={f.value} onChange={(e) => setF({ ...f, value: e.target.value })} /></Field></div>
          <Field label="Métrica"><NativeSelect value={f.metric} onChange={(e) => setF({ ...f, metric: e.target.value })}>{["tiempo_horas", "rondas_aclaracion", "cobertura_pct", "pendientes_sin_seguimiento"].map((k) => <option key={k} value={k}>{METRIC_LABEL[k]}</option>)}</NativeSelect></Field>
          <Field label="Evidencia *"><Input value={f.source_evidence} onChange={(e) => setF({ ...f, source_evidence: e.target.value })} placeholder="Hilo de correo anonimizado, hoja de tiempos…" /></Field>
          <Field label="Persona que midió"><Input value={f.person} onChange={(e) => setF({ ...f, person: e.target.value })} /></Field>
          <Field label="Cómo se midió"><Textarea rows={2} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
          <label className="flex items-start gap-2 text-xs"><input type="checkbox" className="mt-0.5" checked={f.is_real_data} onChange={(e) => setF({ ...f, is_real_data: e.target.checked })} /> Declaro que es una medición real del proceso manual (no estimada ni inventada).</label>
        </div>
        <DialogFooter><Button variant="outline" onClick={() => onOpenChange(false)}>Cancelar</Button><Button disabled={!f.case_id || f.value === "" || m.isPending} onClick={() => m.mutate()}>Guardar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function Reports() {
  const q = useQuery({ queryKey: ["reports"], queryFn: () => api.get<any>("/api/reports") });
  const [open, setOpen] = useState(false);
  if (q.isLoading) return <><PageHeader title="Reportes" /><LoadingGrid /></>;
  if (q.error) return <><PageHeader title="Reportes" /><ErrorState error={q.error} onRetry={() => q.refetch()} /></>;
  const r = q.data;
  const imp = r.impact;
  const statuses = ["pendiente", "en_progreso", "en_revision", "bloqueada", "completada", "cancelada"] as Status[];
  return (
    <>
      <PageHeader title="Reportes" description="Estadísticas calculadas desde la base de datos. Las métricas de impacto se comparan con las metas de la propuesta."
        actions={<><Button variant="outline" asChild><a href={withAccess("/api/impact/template.csv")}><Download /> Plantilla CSV</a></Button><Button onClick={() => setOpen(true)}><Plus /> Línea base</Button></>} />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Cumplimiento de fechas" value={r.compliance.pct_on_time == null ? "—" : `${r.compliance.pct_on_time}%`} hint={`${r.compliance.on_time} a tiempo · ${r.compliance.late} tarde`} icon={Gauge} tone="green" />
        <StatCard label="Abiertas atrasadas" value={r.open_overdue} icon={Gauge} tone="red" />
        <StatCard label="Abiertas sin responsable" value={r.open_no_owner} icon={Gauge} tone="amber" />
        <StatCard label="Ejecuciones registradas" value={r.runs_total} hint="Todas las entradas de bitácora" icon={Gauge} tone="violet" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card><CardHeader><CardTitle>Tareas por tipo y estado</CardTitle><CardDescription>{r.tasks_total} tareas</CardDescription></CardHeader>
          <CardContent className="h-72">{r.by_kind.length === 0 ? <EmptyState title="Sin tareas" /> : (
            <ResponsiveContainer><BarChart data={r.by_kind.map((k: any) => ({ ...k, label: KIND_LABEL[k.kind] ?? k.kind }))} margin={{ left: -20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={tooltipStyle} /><Legend wrapperStyle={{ fontSize: 11 }} />
              {statuses.map((s) => <Bar key={s} dataKey={s} name={STATUS_LABEL[s]} stackId="a" fill={STATUS_COLOR[s]} />)}
            </BarChart></ResponsiveContainer>)}
          </CardContent></Card>
        <Card><CardHeader><CardTitle>Resultados de los agentes</CardTitle><CardDescription>Ejecuciones por resultado (bitácora)</CardDescription></CardHeader>
          <CardContent className="h-72"><ResponsiveContainer><BarChart data={r.agent_outcomes.map((a: any) => ({ ...a, label: AGENT_META[a.agent]?.short }))} margin={{ left: -20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} /><Legend wrapperStyle={{ fontSize: 11 }} />
            <Bar dataKey="ok" stackId="a" fill="#10b981" name="ok" /><Bar dataKey="info_incompleta" stackId="a" fill="#f59e0b" name="info incompleta" /><Bar dataKey="escalado" stackId="a" fill="#8b5cf6" name="escalado" /><Bar dataKey="denegado" stackId="a" fill="#ef4444" name="denegado" /><Bar dataKey="error" stackId="a" fill="#71717a" name="error" radius={[4, 4, 0, 0]} />
          </BarChart></ResponsiveContainer></CardContent></Card>
      </div>
      <Card className="mt-6">
        <CardHeader><CardTitle>Impacto contra las metas de la propuesta</CardTitle><CardDescription>{imp.message} Solo proyectos marcados «de evaluación» y aprobados; la línea base requiere evidencia.</CardDescription></CardHeader>
        <CardContent className="p-0">
          {imp.status === "pendiente" ? <div className="px-5 pb-5"><EmptyState icon={Gauge} title="Medición pendiente" description="Registre los 10 proyectos de evaluación, apruebe sus fichas y cargue la línea base manual. No se muestran cifras sin datos." /></div> : (
            <Table><TableHeader><TableRow><TableHead>Métrica</TableHead><TableHead>Casos</TableHead><TableHead>Línea base</TableHead><TableHead>Sistema</TableHead><TableHead>Cambio</TableHead><TableHead>Meta</TableHead><TableHead>¿Cumple?</TableHead></TableRow></TableHeader>
              <TableBody>{imp.summaries.map((s: any) => <TableRow key={s.metric}><TableCell className="text-sm">{METRIC_LABEL[s.metric]}</TableCell><TableCell className="tabular-nums">{s.n}</TableCell><TableCell className="tabular-nums">{n(s.baseline_mean)}</TableCell><TableCell className="tabular-nums">{n(s.system_mean)}</TableCell><TableCell className="tabular-nums">{s.change_pct == null ? "—" : `${n(s.change_pct)}%`}</TableCell><TableCell className="text-xs text-muted-foreground">{s.target}</TableCell><TableCell>{s.met == null ? "—" : <Badge variant={s.met ? "success" : "destructive"}>{s.met ? "Sí" : "No"}</Badge>}</TableCell></TableRow>)}</TableBody></Table>
          )}
        </CardContent>
      </Card>
      <MeasurementDialog open={open} onOpenChange={setOpen} />
    </>
  );
}
