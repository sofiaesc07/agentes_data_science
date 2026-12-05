import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, CheckCircle2, Copy, Download, FileText, MessagesSquare, Pencil, Play, Send } from "lucide-react";
import { api, withAccess } from "@/lib/api";
import type { AgentResult, ProjectDetail, SpecField } from "@/lib/types";
import { KIND_LABEL, PROJECT_STATUS } from "@/lib/constants";
import { cn, fmtDateTime } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Textarea } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, Field, PriorityBadge, Spinner, StatusBadge } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";
import { TaskPanel, useInvalidateAll } from "@/components/task-dialogs";
import { ResultCard } from "@/pages/agents";

const ESTADO: Record<SpecField["estado"], { label: string; cls: string }> = {
  confirmado: { label: "Confirmado", cls: "bg-emerald-500/12 text-emerald-700 dark:text-emerald-400" },
  extraido: { label: "Extraído", cls: "bg-blue-500/12 text-blue-700 dark:text-blue-400" },
  pendiente: { label: "Pendiente", cls: "bg-muted text-muted-foreground" },
  por_aclarar: { label: "Por aclarar", cls: "bg-amber-500/15 text-amber-700 dark:text-amber-400" },
};

function EditFieldDialog({ projectId, field, onClose }: { projectId: string; field: SpecField | null; onClose: () => void }) {
  const inv = useInvalidateAll();
  const isList = Array.isArray(field?.valor) || ["fuentes_datos", "variables_requeridas", "criterios_aceptacion"].includes(field?.clave ?? "");
  const [val, setVal] = useState(Array.isArray(field?.valor) ? field!.valor.join("\n") : (field?.valor as string) ?? "");
  const m = useMutation({
    mutationFn: async () => {
      await api.post(`/api/projects/${projectId}/confirm`, { field: field!.clave, value: isList ? val.split("\n").map((x) => x.trim()).filter(Boolean) : val.trim() });
      return api.post<AgentResult>(`/api/projects/${projectId}/process`);
    },
    onSuccess: (r) => { toast.success(`Campo confirmado. ${r.message}`); inv(); onClose(); },
    onError: (e: Error) => toast.error(e.message),
  });
  return (
    <Dialog open={!!field} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{field?.etiqueta}</DialogTitle><DialogDescription>Lo que escriba queda como «confirmado por persona» y se regenera la ficha.{isList && " Un elemento por línea."}</DialogDescription></DialogHeader>
        <Textarea rows={6} value={val} onChange={(e) => setVal(e.target.value)} />
        {field?.clave === "fuentes_datos" && <p className="text-xs text-muted-foreground">Indique sistema y tabla/archivo, p. ej. «tabla de facturación del ERP». Nombres genéricos como «base de datos 1» seguirán por aclarar.</p>}
        <DialogFooter><Button variant="outline" onClick={onClose}>Cancelar</Button><Button disabled={!val.trim() || m.isPending} onClick={() => m.mutate()}>{m.isPending && <Spinner />} Confirmar y regenerar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function ProjectDetailPage() {
  const { id } = useParams();
  const inv = useInvalidateAll();
  const q = useQuery({ queryKey: ["project", id], queryFn: () => api.get<ProjectDetail>(`/api/projects/${id}`) });
  const [result, setResult] = useState<AgentResult | null>(null);
  const [editField, setEditField] = useState<SpecField | null>(null);
  const [task, setTask] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [roundMsg, setRoundMsg] = useState("");
  const [reply, setReply] = useState("");
  const [accept, setAccept] = useState(false);
  const [meta, setMeta] = useState<{ title: string; requester: string } | null>(null);
  const process = useMutation({ mutationFn: () => api.post<AgentResult>(`/api/projects/${id}/process`), onSuccess: (r) => { setResult(r); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const approveProposal = useMutation({ mutationFn: (pid: string) => api.post<any>(`/api/proposals/${pid}/approve`, {}), onSuccess: (r) => { (r.ok ? toast.success : toast.error)(r.message); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const round = useMutation({ mutationFn: () => api.post<any>(`/api/projects/${id}/rounds`, { task_ids: selected }), onSuccess: (r) => { setRoundMsg(r.message_text); setSelected([]); toast.success(`Ronda ${r.number} registrada`); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const readReply = useMutation({ mutationFn: () => api.post<AgentResult>(`/api/projects/${id}/reply`, { text: reply }), onSuccess: (r) => { if (r.outcome === "ok") { toast.success(r.data?.message ?? r.message); setReply(""); } else toast.error(r.message); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const rejectProposal = useMutation({ mutationFn: (pid: string) => api.post(`/api/proposals/${pid}/reject`, { note: "La respuesta propuesta no era correcta" }), onSuccess: () => { toast.success("Propuesta rechazada"); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const approve = useMutation({ mutationFn: (v: number) => api.post(`/api/projects/${id}/approve`, { version: v, accept_pending: accept }), onSuccess: () => { toast.success("Ficha aprobada"); inv(); }, onError: (e: Error) => toast.error(e.message) });
  const saveMeta = useMutation({ mutationFn: (body: any) => api.patch(`/api/projects/${id}`, body), onSuccess: () => { toast.success("Proyecto actualizado"); setMeta(null); inv(); }, onError: (e: Error) => toast.error(e.message) });

  if (q.isLoading) return <div className="space-y-4"><Skeleton className="h-8 w-1/3" /><Skeleton className="h-32" /><Skeleton className="h-96" /></div>;
  if (q.error) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const p = q.data!;
  const spec = p.specs[p.specs.length - 1];
  const closed = ["aprobada", "cancelada"].includes(p.status);
  const openQuestions = p.tasks.filter((t) => t.kind === "pregunta" && t.status === "pendiente");
  const planProposal = p.proposals.find((x) => x.action_type === "registrar_pendientes");
  const replyProposals = p.proposals.filter((x) => x.action_type === "registrar_respuesta");
  const unanswered = p.tasks.some((t) => t.kind === "pregunta" && ["pendiente", "en_progreso"].includes(t.status));
  return (
    <>
      <Link to="/proyectos" className="mb-4 inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"><ArrowLeft className="size-3.5" /> Proyectos</Link>
      <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2"><Badge variant={PROJECT_STATUS[p.status]?.variant}>{PROJECT_STATUS[p.status]?.label}</Badge><span className="text-xs text-muted-foreground">{p.case_id ?? p.id.slice(0, 8)} · {p.channel} · recibida {fmtDateTime(p.received_at_utc)}</span>{p.is_evaluation && <Badge variant="outline">Evaluación</Badge>}</div>
          <h1 className="mt-2 text-xl font-semibold tracking-tight">{p.title || "(sin título)"}</h1>
          <p className="text-sm text-muted-foreground">{p.requester || "Solicitante no identificado"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => setMeta({ title: p.title, requester: p.requester })}><Pencil /> Editar</Button>
          {spec && <Button variant="outline" size="sm" asChild><a href={withAccess(`/api/projects/${p.id}/spec.md`)}><Download /> Ficha .md</a></Button>}
          <Button size="sm" disabled={closed || process.isPending} onClick={() => process.mutate()}>{process.isPending ? <Spinner /> : <Play />} {spec ? "Reprocesar con agentes" : "Procesar con agentes"}</Button>
        </div>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-4">
        {[["Cobertura de obligatorios", spec ? `${spec.coverage_pct}%` : "—"], ["Versión de ficha", spec ? `v${spec.version}${spec.approved ? " · aprobada" : ""}` : "—"], ["Tareas abiertas", `${p.tasks_open}/${p.tasks_total}`], ["Rondas de aclaración", p.rounds.length]].map(([l, v]) => (
          <Card key={l as string} className="p-4"><p className="text-xs text-muted-foreground">{l}</p><p className="mt-1 text-lg font-semibold tabular-nums">{v}</p></Card>
        ))}
      </div>

      {result && <div className="mb-6"><ResultCard r={result} /></div>}
      {planProposal && !closed && (
        <Card className="mb-6 border-primary/30 bg-primary/5"><CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
          <div className="flex-1"><p className="text-sm font-medium">El Agente 4 propone {planProposal.payload.items.length} tareas de seguimiento, cada una con recordatorio en el calendario propio.</p><p className="text-xs text-muted-foreground">{planProposal.rationale} Revise el detalle o excluya elementos en Agentes IA → Aprobaciones.</p></div>
          <div className="flex gap-2"><Button size="sm" variant="outline" asChild><Link to="/agentes?tab=aprobaciones">Revisar</Link></Button><Button size="sm" disabled={approveProposal.isPending} onClick={() => approveProposal.mutate(planProposal.id)}><CheckCircle2 /> Aprobar todo</Button></div>
        </CardContent></Card>
      )}

      <Tabs defaultValue="ficha">
        <TabsList><TabsTrigger value="ficha"><FileText className="size-3.5" />Ficha técnica</TabsTrigger><TabsTrigger value="tareas">Tareas ({p.tasks.length})</TabsTrigger><TabsTrigger value="aclaraciones"><MessagesSquare className="size-3.5" />Aclaraciones</TabsTrigger><TabsTrigger value="solicitud">Solicitud original</TabsTrigger></TabsList>

        <TabsContent value="ficha">
          {!spec ? <EmptyState icon={FileText} title="Aún no hay ficha" description="Procese el proyecto con los agentes para generar la primera versión." action={<Button onClick={() => process.mutate()} disabled={process.isPending}><Play /> Procesar</Button>} /> : (
            <div className="grid gap-6 xl:grid-cols-[1fr_320px]">
              <Card><CardContent className="p-0">
                <Table><TableHeader><TableRow><TableHead className="w-56">Campo</TableHead><TableHead className="w-28">Estado</TableHead><TableHead>Valor</TableHead><TableHead className="w-10"></TableHead></TableRow></TableHeader>
                  <TableBody>{spec.spec.campos.map((f) => (
                    <TableRow key={f.clave} className="align-top">
                      <TableCell className="text-sm font-medium">{f.etiqueta}{f.obligatorio && <span className="text-destructive"> *</span>}</TableCell>
                      <TableCell><span className={cn("rounded-md px-2 py-0.5 text-[11px] font-medium", ESTADO[f.estado].cls)}>{ESTADO[f.estado].label}</span></TableCell>
                      <TableCell className="text-sm">
                        {Array.isArray(f.valor) ? <ul className="list-disc pl-4">{f.valor.map((v) => <li key={v}>{v}</li>)}</ul> : f.valor || <span className="text-muted-foreground">—</span>}
                        {f.nota && <p className="mt-1 text-xs text-amber-700 dark:text-amber-400">{f.nota}</p>}
                        {f.evidencia && f.estado !== "pendiente" && <p className="mt-1 line-clamp-2 text-[11px] text-muted-foreground">Evidencia: «{f.evidencia}»</p>}
                      </TableCell>
                      <TableCell>{!closed && <Button variant="ghost" size="icon" className="size-7" onClick={() => setEditField(f)}><Pencil className="size-3.5" /></Button>}</TableCell>
                    </TableRow>))}</TableBody></Table>
              </CardContent></Card>
              <div className="space-y-4">
                <Card><CardHeader><CardTitle>Aprobación</CardTitle><CardDescription>Nada se cierra sin aprobación humana.</CardDescription></CardHeader>
                  <CardContent className="space-y-3">
                    {p.status === "aprobada" ? <p className="text-sm text-emerald-600">Aprobada por {p.approved_by} · {fmtDateTime(p.approved_at_utc)}{p.approved_with_pending && " (con pendientes)"}</p> : <>
                      {spec.missing.length > 0 && <p className="text-xs text-muted-foreground">Obligatorios pendientes: {spec.missing.join(", ")}</p>}
                      {spec.missing.length > 0 && <label className="flex items-start gap-2 text-xs"><input type="checkbox" checked={accept} onChange={(e) => setAccept(e.target.checked)} className="mt-0.5" /> Aprobar con pendientes (queda registrado)</label>}
                      <Button className="w-full" disabled={closed || approve.isPending || (spec.missing.length > 0 && !accept)} onClick={() => approve.mutate(spec.version)}><CheckCircle2 /> Aprobar ficha v{spec.version}</Button>
                    </>}
                  </CardContent></Card>
                {spec.issues.length > 0 && <Card><CardHeader><CardTitle>Hallazgos de validación</CardTitle></CardHeader><CardContent className="space-y-2">{spec.issues.map((i, k) => <div key={k} className="text-xs"><Badge variant={i.severidad === "error" ? "destructive" : "warning"} className="mr-1.5">{i.tipo}</Badge>{i.mensaje}</div>)}</CardContent></Card>}
                <Card><CardHeader><CardTitle>Versiones</CardTitle></CardHeader><CardContent className="space-y-1.5">{p.specs.slice().reverse().map((s) => <div key={s.id} className="flex items-center justify-between text-xs"><span>v{s.version} · {fmtDateTime(s.created_at_utc)}</span><span className="tabular-nums">{s.coverage_pct}%{s.approved && " ✓"}</span></div>)}</CardContent></Card>
              </div>
            </div>
          )}
        </TabsContent>

        <TabsContent value="tareas">
          {p.tasks.length === 0 ? <EmptyState title="Sin tareas" description="Las propone el Agente 4 al procesar; se crean al aprobarlas." /> : (
            <Card><CardContent className="p-0"><Table><TableHeader><TableRow><TableHead>Tarea</TableHead><TableHead>Tipo</TableHead><TableHead>Estado</TableHead><TableHead>Prioridad</TableHead><TableHead>Responsable</TableHead><TableHead>Fecha límite</TableHead></TableRow></TableHeader>
              <TableBody>{p.tasks.map((t) => <TableRow key={t.id} className="cursor-pointer" onClick={() => setTask(t.id)}><TableCell className="max-w-md"><p className="truncate text-sm">{t.title}</p>{t.answer && <p className="truncate text-xs text-muted-foreground">↳ {t.answer}</p>}</TableCell><TableCell><Badge variant="secondary">{KIND_LABEL[t.kind]}</Badge></TableCell><TableCell><StatusBadge status={t.status} /></TableCell><TableCell><PriorityBadge priority={t.priority} /></TableCell><TableCell className="text-sm">{t.owner ?? <span className="text-amber-600">—</span>}</TableCell><TableCell className={cn("text-xs", t.overdue && "font-medium text-destructive")}>{fmtDateTime(t.due_at_utc)}</TableCell></TableRow>)}</TableBody></Table></CardContent></Card>
          )}
        </TabsContent>

        <TabsContent value="aclaraciones">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card><CardHeader><CardTitle>Registrar ronda de aclaración</CardTitle><CardDescription>El sistema no envía correos: genera el mensaje, usted lo envía y registra la ronda. Las preguntas pasan a «En progreso».</CardDescription></CardHeader>
              <CardContent className="space-y-2">
                {openQuestions.length === 0 ? <p className="text-sm text-muted-foreground">No hay preguntas pendientes de enviar.</p> : openQuestions.map((t) => (
                  <label key={t.id} className="flex items-start gap-2 rounded-lg border p-2.5 text-sm"><input type="checkbox" className="mt-1" checked={selected.includes(t.id)} onChange={() => setSelected(selected.includes(t.id) ? selected.filter((x) => x !== t.id) : [...selected, t.id])} />{t.title.replace(/^Pregunta:\s*/, "")}</label>
                ))}
                {openQuestions.length > 0 && <div className="flex gap-2 pt-1"><Button size="sm" variant="outline" onClick={() => setSelected(openQuestions.map((t) => t.id))}>Seleccionar todas</Button><Button size="sm" disabled={!selected.length || round.isPending} onClick={() => round.mutate()}><Send /> Registrar ronda enviada</Button></div>}
                {roundMsg && <div className="mt-3"><Textarea readOnly rows={8} value={roundMsg} className="text-xs" /><Button size="sm" variant="ghost" className="mt-1" onClick={() => { navigator.clipboard.writeText(roundMsg); toast.success("Mensaje copiado"); }}><Copy /> Copiar mensaje</Button></div>}
              </CardContent></Card>
            <Card><CardHeader><CardTitle>Rondas registradas ({p.rounds.length})</CardTitle><CardDescription>Abra una pregunta para registrar la respuesta del solicitante.</CardDescription></CardHeader>
              <CardContent className="space-y-3">
                {p.rounds.length === 0 && <p className="text-sm text-muted-foreground">Sin rondas.</p>}
                {p.rounds.map((r) => <div key={r.id} className="rounded-lg border p-3"><p className="text-sm font-medium">Ronda {r.number}</p><p className="text-xs text-muted-foreground">{r.sent_by} · {fmtDateTime(r.sent_at_utc)} · {r.task_ids.length} preguntas</p></div>)}
                {p.tasks.filter((t) => t.kind === "pregunta" && t.status === "en_progreso").map((t) => <button key={t.id} onClick={() => setTask(t.id)} className="flex w-full items-center justify-between rounded-lg bg-blue-500/5 px-3 py-2 text-left text-sm hover:bg-blue-500/10"><span className="truncate">{t.title.replace(/^Pregunta:\s*/, "")}</span><span className="ml-2 shrink-0 text-xs text-primary">Responder →</span></button>)}
              </CardContent></Card>
            <Card className="lg:col-span-2"><CardHeader><CardTitle>Respuesta del solicitante</CardTitle><CardDescription>Pegue la respuesta tal como llegó. El Agente 4 propone qué pregunta contesta cada parte, con la cita exacta; nada se registra hasta que usted lo apruebe.</CardDescription></CardHeader>
              <CardContent className="space-y-3">
                <Textarea rows={5} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Texto del correo o de la nota de la llamada" disabled={!unanswered} />
                <Button size="sm" disabled={!unanswered || reply.trim().length < 2 || readReply.isPending} onClick={() => readReply.mutate()}>{readReply.isPending ? <Spinner /> : <MessagesSquare />} Leer con el Agente 4</Button>
                {!unanswered && <p className="text-sm text-muted-foreground">No hay preguntas abiertas en este proyecto.</p>}
                {replyProposals.map((x) => (
                  <div key={x.id} className="rounded-lg border p-3">
                    <p className="text-sm font-medium">{x.payload.pregunta}</p>
                    <p className="mt-1 text-sm">{x.payload.respuesta}</p>
                    <p className="mt-1 text-xs text-muted-foreground">Cita: «{x.payload.evidencia}»</p>
                    <div className="mt-2 flex gap-2"><Button size="sm" variant="outline" disabled={rejectProposal.isPending} onClick={() => rejectProposal.mutate(x.id)}>Rechazar</Button><Button size="sm" disabled={approveProposal.isPending} onClick={() => approveProposal.mutate(x.id)}><CheckCircle2 /> Aprobar respuesta</Button></div>
                  </div>
                ))}
              </CardContent></Card>
          </div>
        </TabsContent>

        <TabsContent value="solicitud"><Card><CardContent className="p-5"><pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">{p.raw_text}</pre></CardContent></Card></TabsContent>
      </Tabs>

      {editField && <EditFieldDialog projectId={p.id} field={editField} onClose={() => setEditField(null)} />}
      <TaskPanel taskId={task} onOpenChange={(o) => !o && setTask(null)} />
      <Dialog open={!!meta} onOpenChange={(o) => !o && setMeta(null)}>
        <DialogContent><DialogHeader><DialogTitle>Editar proyecto</DialogTitle></DialogHeader>
          {meta && <div className="grid gap-3"><Field label="Título"><Input value={meta.title} onChange={(e) => setMeta({ ...meta, title: e.target.value })} /></Field><Field label="Solicitante"><Input value={meta.requester} onChange={(e) => setMeta({ ...meta, requester: e.target.value })} /></Field></div>}
          <DialogFooter className="sm:justify-between">
            <Button variant="ghost" className="text-destructive" disabled={p.status === "aprobada" || p.status === "cancelada"} onClick={() => saveMeta.mutate({ cancel: true })}>Cancelar proyecto</Button>
            <Button onClick={() => saveMeta.mutate({ title: meta?.title, requester: meta?.requester })}>Guardar</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
