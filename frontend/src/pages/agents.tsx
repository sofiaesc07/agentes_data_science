import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, CircleHelp, FileSearch, ListChecks, Play, RefreshCw, ScanText, ShieldCheck, Sparkles, Timer, X } from "lucide-react";
import { api } from "@/lib/api";
import type { AgentResult, Project, Proposal, Run } from "@/lib/types";
import { ACTION_LABEL, AGENT_META } from "@/lib/constants";
import { cn, fmtDateTime } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, NativeSelect } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { AgentAvatar, EmptyState, ErrorState, OutcomeBadge, PageHeader, Spinner } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";
import { useInvalidateAll } from "@/components/task-dialogs";

const ICONS: Record<string, React.ElementType> = { agente_1_interpretacion: ScanText, agente_2_validacion: ShieldCheck, agente_3_especificacion: FileSearch, agente_4_seguimiento: Timer };
const IO: Record<string, [string, string]> = {
  agente_1_interpretacion: ["Texto de la solicitud", "Elementos + evidencia literal"],
  agente_2_validacion: ["Elementos (JSON)", "Faltantes, contradicciones, preguntas"],
  agente_3_especificacion: ["Elementos + validación", "Ficha técnica y cobertura"],
  agente_4_seguimiento: ["Preguntas y pendientes", "Recordatorios sin conflictos"],
};
const ROLE: Record<string, string> = {
  agente_1_interpretacion: "Identifica problema, objetivo, entregable, fuentes, variables y fechas en la solicitud.",
  agente_2_validacion: "Compara contra la plantilla .yaml; rechaza fuentes genéricas y detecta contradicciones.",
  agente_3_especificacion: "Llena la ficha; lo no confirmado queda pendiente, nunca supuesto.",
  agente_4_seguimiento: "Propone pendientes y recordatorios; vigila vencidos leyendo estados reales en la base.",
};

export function AgentPipeline({ compact = false }: { compact?: boolean }) {
  const { data } = useQuery({ queryKey: ["agents"], queryFn: () => api.get<any>("/api/agents") });
  const agents = data?.agents ?? Object.keys(AGENT_META).map((name) => ({ name, display_name: name }));
  return (
    <div>
      {compact && <div className="mb-4 flex items-center justify-between"><div><p className="text-sm font-semibold">Flujo multiagente</p><p className="text-xs text-muted-foreground">Los agentes se pasan JSON con esquema; una persona aprueba lo que cambia datos.</p></div></div>}
      <div className="grid gap-3 md:grid-cols-4">
        {agents.map((a: any, i: number) => {
          const Icon = ICONS[a.name] ?? Sparkles;
          const m = AGENT_META[a.name];
          return (
            <div key={a.name} className="relative">
              <div className={cn("h-full rounded-xl border bg-card p-4 transition hover:-translate-y-0.5 hover:shadow-md", compact && "p-3.5")}>
                <div className="flex items-center gap-3">
                  <div className={cn("grid size-10 place-items-center rounded-lg bg-gradient-to-br text-white shadow-sm", m?.color)}><Icon className="size-5" /></div>
                  <div className="min-w-0"><p className="text-[11px] font-medium text-muted-foreground">Agente {i + 1}</p><p className="truncate text-sm font-semibold">{m?.short}</p></div>
                </div>
                {!compact && <p className="mt-3 text-xs leading-relaxed text-muted-foreground">{ROLE[a.name]}</p>}
                <div className="mt-3 space-y-1 text-[11px]">
                  <p className="flex gap-1.5"><span className="text-muted-foreground">Entra:</span> <span className="font-medium">{IO[a.name]?.[0]}</span></p>
                  <p className="flex gap-1.5"><span className="text-muted-foreground">Sale:</span> <span className="font-medium">{IO[a.name]?.[1]}</span></p>
                </div>
                {a.runs !== undefined && (
                  <div className="mt-3 flex items-center gap-3 border-t pt-2.5 text-[11px] text-muted-foreground">
                    <span><b className="text-foreground tabular-nums">{a.runs}</b> ejecuciones</span>
                    <span><b className={cn("tabular-nums", a.denied ? "text-destructive" : "text-foreground")}>{a.denied}</b> rechazos</span>
                  </div>
                )}
              </div>
              {i < 3 && (
                <svg className="absolute -right-3 top-1/2 z-10 hidden -translate-y-1/2 md:block" width="24" height="12" viewBox="0 0 24 12">
                  <line x1="0" y1="6" x2="18" y2="6" stroke="var(--primary)" strokeWidth="2" className="animate-flow" />
                  <path d="M17 2 L22 6 L17 10" fill="none" stroke="var(--primary)" strokeWidth="2" />
                </svg>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function ResultCard({ r }: { r: AgentResult }) {
  const tone = r.outcome === "ok" ? "border-emerald-500/30 bg-emerald-500/5" : r.outcome === "denegado" || r.outcome === "error" ? "border-destructive/30 bg-destructive/5" : "border-amber-500/30 bg-amber-500/5";
  return (
    <div className={cn("rounded-xl border p-4", tone)}>
      <div className="flex flex-wrap items-center gap-2"><OutcomeBadge outcome={r.outcome} /><span className="text-xs text-muted-foreground">{r.agent} · {r.action}</span></div>
      <p className="mt-2 text-sm">{r.message}</p>
      {r.missing_information?.length > 0 && <p className="mt-1 text-xs text-muted-foreground">Falta: {r.missing_information.join(", ")}</p>}
      {r.data?.summary && <p className="mt-2 text-sm text-muted-foreground">{r.data.summary}</p>}
      {r.data?.found && <div className="mt-2 text-sm"><p><b>{r.data.title}</b> — estado registrado <b>{r.data.registered_status}</b>, fijado por {r.data.status_set_by} ({r.data.status_set_at}, origen {r.data.status_source}).</p>{r.data.warnings.map((w: string) => <p key={w} className="text-xs text-amber-700 dark:text-amber-400">⚠ {w}</p>)}</div>}
      <p className="mt-2 font-mono text-[10px] text-muted-foreground">correlación {r.correlation_id}</p>
    </div>
  );
}

function ProposalCard({ p }: { p: Proposal }) {
  const inv = useInvalidateAll();
  const [excluded, setExcluded] = useState<number[]>([]);
  const approve = useMutation({
    mutationFn: () => api.post<any>(`/api/proposals/${p.id}/approve`, { overrides: excluded.length ? { excluir: excluded } : null }),
    onSuccess: (r) => { (r.ok ? toast.success : toast.error)(r.message, r.google ? { description: `Google Calendar: ${r.google.created ?? 0} eventos publicados${r.google.errors > 0 ? `, ${r.google.errors} con error` : ""}.` } : undefined); inv(); }, onError: (e: Error) => toast.error(e.message),
  });
  const reject = useMutation({ mutationFn: () => api.post(`/api/proposals/${p.id}/reject`, { note: "rechazada desde Agentes IA" }), onSuccess: () => { toast("Propuesta rechazada: no se modificó nada."); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const items: any[] = p.payload?.items ?? [];
  return (
    <Card>
      <CardHeader className="flex-row items-start gap-3">
        <AgentAvatar name={p.agent} size="sm" />
        <div className="flex-1"><CardTitle>{ACTION_LABEL[p.action_type] ?? p.action_type}</CardTitle><CardDescription>{p.rationale}</CardDescription></div>
        <span className="text-xs text-muted-foreground">{fmtDateTime(p.requested_at)}</span>
      </CardHeader>
      <CardContent>
        {items.length > 0 && (
          <div className="mb-3 overflow-hidden rounded-lg border">
            <Table><TableHeader><TableRow><TableHead className="w-8"></TableHead><TableHead>Pendiente</TableHead><TableHead>Plazo</TableHead><TableHead>Recordatorio</TableHead></TableRow></TableHeader>
              <TableBody>{items.map((it, i) => (
                <TableRow key={i} className={cn(excluded.includes(i) && "opacity-40")}>
                  <TableCell><input type="checkbox" checked={!excluded.includes(i)} onChange={() => setExcluded(excluded.includes(i) ? excluded.filter((x) => x !== i) : [...excluded, i])} /></TableCell>
                  <TableCell className="max-w-md"><p className="truncate text-sm">{it.title}</p><p className="text-[11px] text-muted-foreground">{it.kind === "pregunta" ? `Pregunta · campo ${it.field_key}` : "Revisión de ficha"}</p></TableCell>
                  <TableCell className="text-xs">{fmtDateTime(it.due_at_utc)}</TableCell>
                  <TableCell className="text-xs">{fmtDateTime(it.reminder_utc)}</TableCell>
                </TableRow>))}
              </TableBody></Table>
          </div>
        )}
        {p.payload?.reminder_utc && <p className="mb-3 text-sm">Nuevo recordatorio: <b>{fmtDateTime(p.payload.reminder_utc)}</b>{p.payload.new_due_utc && <> · nuevo plazo <b>{fmtDateTime(p.payload.new_due_utc)}</b></>}</p>}
        {p.payload?.motivo && <p className="mb-3 text-xs text-muted-foreground">{p.payload.motivo}</p>}
        <div className="flex gap-2">
          <Button size="sm" disabled={approve.isPending || excluded.length === items.length && items.length > 0} onClick={() => approve.mutate()}>{approve.isPending ? <Spinner /> : <Check />} Aprobar</Button>
          <Button size="sm" variant="outline" disabled={reject.isPending} onClick={() => reject.mutate()}><X /> Rechazar</Button>
        </div>
      </CardContent>
    </Card>
  );
}

export function ApprovalsList() {
  const q = useQuery({ queryKey: ["proposals", "pending"], queryFn: () => api.get<Proposal[]>("/api/proposals?status=pending") });
  if (q.isLoading) return <Skeleton className="h-40" />;
  if (q.error) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data!.length) return <EmptyState icon={ListChecks} title="Sin solicitudes de aprobación" description="Cuando un agente proponga pendientes, recordatorios o seguimientos, aparecerán aquí." />;
  return <div className="grid gap-4">{q.data!.map((p) => <ProposalCard key={p.id} p={p} />)}</div>;
}

export default function Agents() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") ?? "ejecutar";
  const inv = useInvalidateAll();
  const { data: agents } = useQuery({ queryKey: ["agents"], queryFn: () => api.get<any>("/api/agents") });
  const { data: projects } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  const runs = useQuery({ queryKey: ["audit", "agents"], queryFn: () => api.get<Run[]>("/api/audit?limit=200"), enabled: tab === "registros" });
  const [pid, setPid] = useState("");
  const [askAgent, setAskAgent] = useState("agente_4_seguimiento");
  const [text, setText] = useState("");
  const [results, setResults] = useState<AgentResult[]>([]);
  const push = (r: AgentResult) => { setResults((x) => [r, ...x].slice(0, 6)); inv(); };
  const process = useMutation({ mutationFn: () => api.post<AgentResult>(`/api/projects/${pid}/process`), onSuccess: push, onError: (e: Error) => toast.error(e.message) });
  const tracking = useMutation({ mutationFn: () => api.post<AgentResult>("/api/agents/tracking"), onSuccess: push, onError: (e: Error) => toast.error(e.message) });
  const ask = useMutation({ mutationFn: () => api.post<AgentResult>("/api/agents/ask", { agent: askAgent, text }), onSuccess: push, onError: (e: Error) => toast.error(e.message) });
  const agentRuns = (runs.data ?? []).filter((r) => r.agent.startsWith("agente") || r.agent === "orquestador");
  return (
    <>
      <PageHeader title="Agentes IA" description="Ejecute los cuatro agentes, revise sus resultados, apruebe sus propuestas y consulte sus registros." />
      <AgentPipeline />
      <Tabs value={tab} onValueChange={(v) => setSp({ tab: v })} className="mt-6">
        <TabsList><TabsTrigger value="ejecutar"><Play className="size-3.5" />Ejecutar</TabsTrigger><TabsTrigger value="aprobaciones"><ListChecks className="size-3.5" />Aprobaciones</TabsTrigger><TabsTrigger value="registros">Registros</TabsTrigger><TabsTrigger value="gobernanza"><ShieldCheck className="size-3.5" />Gobernanza</TabsTrigger></TabsList>

        <TabsContent value="ejecutar">
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-4">
              <Card>
                <CardHeader><CardTitle>Procesar un proyecto</CardTitle><CardDescription>Interpretación → Validación → Especificación → Seguimiento.</CardDescription></CardHeader>
                <CardContent className="flex gap-2">
                  <NativeSelect value={pid} onChange={(e) => setPid(e.target.value)}><option value="">Seleccionar proyecto…</option>{projects?.filter((p) => !["aprobada", "cancelada"].includes(p.status)).map((p) => <option key={p.id} value={p.id}>{p.case_id ? `${p.case_id} · ` : ""}{p.title || "(sin título)"}</option>)}</NativeSelect>
                  <Button disabled={!pid || process.isPending} onClick={() => process.mutate()}>{process.isPending ? <Spinner /> : <Play />} Ejecutar</Button>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Revisión de seguimiento (Agente 4)</CardTitle><CardDescription>Consulta los estados reales en la base y propone acciones; no cambia ningún estado.</CardDescription></CardHeader>
                <CardContent><Button variant="outline" disabled={tracking.isPending} onClick={() => tracking.mutate()}>{tracking.isPending ? <Spinner /> : <RefreshCw />} Actualizar seguimiento</Button></CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Preguntar a un agente</CardTitle><CardDescription>Ejemplos: «¿qué pendientes están vencidos?» o «estado: Revisar y aprobar la ficha técnica». Las órdenes fuera de su rol se rechazan y quedan registradas.</CardDescription></CardHeader>
                <CardContent className="space-y-2">
                  <NativeSelect value={askAgent} onChange={(e) => setAskAgent(e.target.value)}><option value="agente_4_seguimiento">Agente 4 · Seguimiento</option><option value="agente_1_interpretacion">Agente 1 · Interpretación</option></NativeSelect>
                  <div className="flex gap-2"><Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Escriba la solicitud…" onKeyDown={(e) => e.key === "Enter" && text.trim() && ask.mutate()} /><Button disabled={!text.trim() || ask.isPending} onClick={() => ask.mutate()}>Enviar</Button></div>
                </CardContent>
              </Card>
            </div>
            <div>
              <p className="mb-3 text-sm font-medium">Resultados de esta sesión</p>
              {results.length === 0 ? <EmptyState icon={Sparkles} title="Aún no ha ejecutado agentes" description="Los resultados (incluidos rechazos y errores) aparecerán aquí y quedan en la bitácora." /> : <div className="space-y-3">{results.map((r) => <ResultCard key={r.correlation_id + r.action} r={r} />)}</div>}
              {results[0]?.data?.findings?.length > 0 && (
                <Card className="mt-4"><CardHeader><CardTitle>Hallazgos del Agente 4</CardTitle></CardHeader><CardContent className="space-y-2">
                  {results[0].data.findings.slice(0, 12).map((f: any, i: number) => <div key={i} className="rounded-lg border p-3 text-sm"><div className="flex items-center gap-2"><Badge variant={f.severity === "alta" ? "destructive" : f.severity === "media" ? "warning" : "muted"}>{f.kind.replace("_", " ")}</Badge><span className="truncate font-medium">{f.title}</span></div><p className="mt-1 text-xs text-muted-foreground">{f.message}</p></div>)}
                </CardContent></Card>
              )}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="aprobaciones"><ApprovalsList /></TabsContent>

        <TabsContent value="registros">
          <Card><CardContent className="p-0">
            {runs.isLoading ? <Skeleton className="m-4 h-40" /> : runs.error ? <div className="p-4"><ErrorState error={runs.error} /></div> : agentRuns.length === 0 ? <div className="p-6"><EmptyState title="Sin ejecuciones" /></div> : (
              <Table><TableHeader><TableRow><TableHead>Fecha</TableHead><TableHead>Agente</TableHead><TableHead>Acción</TableHead><TableHead>Resultado</TableHead><TableHead>Herramientas</TableHead><TableHead className="text-right">ms</TableHead></TableRow></TableHeader>
                <TableBody>{agentRuns.slice(0, 80).map((r) => <TableRow key={r.id}><TableCell className="text-xs whitespace-nowrap">{fmtDateTime(r.started_at)}</TableCell><TableCell><div className="flex items-center gap-2"><AgentAvatar name={r.agent} size="sm" /><span className="text-xs">{AGENT_META[r.agent]?.short ?? r.agent}</span></div></TableCell><TableCell className="text-xs">{r.action}</TableCell><TableCell><OutcomeBadge outcome={r.outcome} /></TableCell><TableCell className="max-w-xs truncate text-[11px] text-muted-foreground">{r.tools.join(", ")}</TableCell><TableCell className="text-right text-xs tabular-nums">{r.duration_ms?.toFixed(0)}</TableCell></TableRow>)}</TableBody></Table>
            )}
          </CardContent></Card>
        </TabsContent>

        <TabsContent value="gobernanza">
          <div className="grid gap-4 lg:grid-cols-2">
            {agents?.agents.map((a: any) => (
              <Card key={a.name}><CardHeader className="flex-row items-center gap-3"><AgentAvatar name={a.name} /><div><CardTitle>{a.display_name}</CardTitle><CardDescription className="font-mono">{a.name}</CardDescription></div></CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <p className="text-muted-foreground">{a.system_prompt.replace("{campos}", "…")}</p>
                  <div><p className="mb-1 font-medium">Acciones permitidas</p><div className="flex flex-wrap gap-1">{a.actions.map((x: string) => <Badge key={x} variant="secondary">{x}</Badge>)}</div></div>
                  <div><p className="mb-1 font-medium">Herramientas</p><div className="flex flex-wrap gap-1">{a.tools.map((x: string) => <Badge key={x} variant="outline">{x}</Badge>)}</div></div>
                  <div><p className="mb-1 font-medium">Puede proponer</p><div className="flex flex-wrap gap-1">{a.proposals.length ? a.proposals.map((x: string) => <Badge key={x}>{x}</Badge>) : <span className="text-muted-foreground">Nada (solo entrega JSON)</span>}</div></div>
                </CardContent></Card>
            ))}
            <Card className="lg:col-span-2"><CardHeader><CardTitle className="flex items-center gap-2"><CircleHelp className="size-4" />¿Cómo conoce el Agente 4 el estado de las tareas?</CardTitle></CardHeader>
              <CardContent className="grid gap-3 text-sm md:grid-cols-3">
                {[["1. Una persona actúa", "Mueve la tarea en el tablero, registra la respuesta del solicitante o aprueba la ficha."], ["2. El backend valida y audita", "Revisa que la transición esté permitida, guarda el estado en la base y anota autor, hora, origen y motivo en el historial."], ["3. El agente lee la base", "Consulta los estados reales, los plazos y el historial; detecta vencidos, bloqueos y faltantes, y solo propone acciones."]].map(([t, d], i) => (
                  <div key={i} className="rounded-lg border bg-muted/30 p-3"><p className="font-medium">{t}</p><p className="mt-1 text-xs text-muted-foreground">{d}</p></div>
                ))}
                <p className="text-xs text-muted-foreground md:col-span-3">Nunca da por completada una tarea porque venció ni porque exista un evento en el calendario. Prohibido para cualquier agente: {agents?.forbidden.join(", ")}.</p>
              </CardContent></Card>
          </div>
        </TabsContent>
      </Tabs>
    </>
  );
}
