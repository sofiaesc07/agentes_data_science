import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CalendarClock, CheckCircle2, Clock3, MessageSquare, Pencil, Send, UserRound } from "lucide-react";
import { api } from "@/lib/api";
import type { Project, Status, TaskDetail } from "@/lib/types";
import { KIND_LABEL, STATUS_LABEL } from "@/lib/constants";
import { cn, fmtDateTime, gtToUtcIso, utcToGtInput } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ErrorState, Field, PriorityBadge, Spinner, StatusBadge } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";

export function useInvalidateAll() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries();
}

export function TaskFormDialog({ open, onOpenChange, task }: { open: boolean; onOpenChange: (o: boolean) => void; task?: TaskDetail | null }) {
  const inv = useInvalidateAll();
  const due = utcToGtInput(task?.due_at_utc);
  const [f, setF] = useState({ title: task?.title ?? "", description: task?.description ?? "", owner: task?.owner ?? "", priority: task?.priority ?? "media", date: due.date, time: due.time, request_id: task?.request_id ?? "" });
  const { data: projects } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects"), enabled: open && !task });
  const m = useMutation({
    mutationFn: () => {
      const due_at_utc = f.date ? gtToUtcIso(f.date, f.time || "17:00") : null;
      if (task) return api.patch(`/api/tasks/${task.id}`, { revision: task.revision, title: f.title, description: f.description, owner: f.owner || null, clear_owner: !f.owner, priority: f.priority, due_at_utc, clear_due: !f.date });
      return api.post("/api/tasks", { title: f.title, description: f.description, owner: f.owner || null, priority: f.priority, due_at_utc, request_id: f.request_id || null });
    },
    onSuccess: () => { toast.success(task ? "Tarea actualizada" : "Tarea creada"); inv(); onOpenChange(false); },
    onError: (e: Error) => toast.error(e.message),
  });
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>{task ? "Editar tarea" : "Nueva tarea"}</DialogTitle>
          <DialogDescription>{task ? "Los cambios quedan auditados. Si alguien más la modificó, se le pedirá recargar." : "Acción manual de seguimiento. Las preguntas al solicitante las crea el Agente 4."}</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3">
          <Field label="Título *"><Input value={f.title} onChange={set("title")} /></Field>
          <Field label="Descripción"><Textarea value={f.description} onChange={set("description")} rows={3} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Responsable" hint="Vacío = sin responsable (no se inventa)"><Input value={f.owner} onChange={set("owner")} /></Field>
            <Field label="Prioridad"><NativeSelect value={f.priority} onChange={set("priority")}>{["baja", "media", "alta", "critica"].map((p) => <option key={p} value={p}>{p}</option>)}</NativeSelect></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Fecha límite (hora de Guatemala)"><Input type="date" value={f.date} onChange={set("date")} /></Field>
            <Field label="Hora"><Input type="time" value={f.time} onChange={set("time")} /></Field>
          </div>
          {!task && (
            <Field label="Proyecto (opcional)">
              <NativeSelect value={f.request_id} onChange={set("request_id")}>
                <option value="">— Sin proyecto —</option>
                {projects?.map((p) => <option key={p.id} value={p.id}>{p.case_id ? `${p.case_id} · ` : ""}{p.title || "(sin título)"}</option>)}
              </NativeSelect>
            </Field>
          )}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancelar</Button>
          <Button disabled={f.title.trim().length < 3 || m.isPending} onClick={() => m.mutate()}>{m.isPending && <Spinner />} Guardar</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function TaskPanel({ taskId, onOpenChange }: { taskId: string | null; onOpenChange: (o: boolean) => void }) {
  const inv = useInvalidateAll();
  const q = useQuery({ queryKey: ["task", taskId], queryFn: () => api.get<TaskDetail>(`/api/tasks/${taskId}`), enabled: !!taskId });
  const { data: cfg } = useQuery({ queryKey: ["config"], queryFn: () => api.get<any>("/api/config") });
  const t = q.data;
  const [newStatus, setNewStatus] = useState<string>("");
  const [reason, setReason] = useState("");
  const [comment, setComment] = useState("");
  const [answer, setAnswer] = useState("");
  const [edit, setEdit] = useState(false);
  const status = useMutation({
    mutationFn: () => api.post(`/api/tasks/${t!.id}/status`, { new_status: newStatus, revision: t!.revision, reason }),
    onSuccess: () => { toast.success(`Estado: ${STATUS_LABEL[newStatus as Status]}`); setNewStatus(""); setReason(""); inv(); },
    onError: (e: Error) => toast.error(e.message),
  });
  const addComment = useMutation({
    mutationFn: () => api.post(`/api/tasks/${t!.id}/comments`, { body: comment }),
    onSuccess: () => { setComment(""); inv(); }, onError: (e: Error) => toast.error(e.message),
  });
  const addAnswer = useMutation({
    mutationFn: () => api.post(`/api/tasks/${t!.id}/answer`, { answer }),
    onSuccess: () => { toast.success("Respuesta registrada: el campo queda confirmado. Reprocese el proyecto para actualizar la ficha."); setAnswer(""); inv(); },
    onError: (e: Error) => toast.error(e.message),
  });
  const sync = useMutation({
    mutationFn: () => api.post<any>(`/api/calendar/google/sync/${t!.id}`),
    onSuccess: (r) => { (r.ok ? toast.success : toast.error)(r.message); inv(); }, onError: (e: Error) => toast.error(e.message),
  });
  const transitions = (t?.allowed_transitions ?? []).filter((s) => !(s === "completada" && (t?.kind === "pregunta" || t?.kind === "revision_ficha")));
  return (
    <Dialog open={!!taskId} onOpenChange={onOpenChange}>
      <DialogContent side="right" className="gap-0 p-0">
        {q.isLoading && <div className="space-y-3 p-6"><Skeleton className="h-6 w-2/3" /><Skeleton className="h-24" /><Skeleton className="h-40" /></div>}
        {q.error && <div className="p-6"><ErrorState error={q.error} onRetry={() => q.refetch()} /></div>}
        {t && (
          <>
            <div className="border-b p-6 pr-12">
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <Badge variant="secondary">{KIND_LABEL[t.kind]}</Badge>
                {t.overdue && <Badge variant="destructive">Vencida</Badge>}
                <span>Rev. {t.revision}</span>
              </div>
              <DialogTitle className="mt-2 text-lg leading-snug">{t.title}</DialogTitle>
              <DialogDescription className="mt-1 whitespace-pre-line">{t.description || "Sin descripción."}</DialogDescription>
            </div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-4 border-b p-6 text-sm sm:grid-cols-4">
              <div><p className="text-xs text-muted-foreground">Estado</p><div className="mt-1"><StatusBadge status={t.status} /></div></div>
              <div><p className="text-xs text-muted-foreground">Prioridad</p><div className="mt-1"><PriorityBadge priority={t.priority} /></div></div>
              <div><p className="text-xs text-muted-foreground">Responsable</p><p className={cn("mt-1 flex items-center gap-1.5", !t.owner && "text-amber-600")}><UserRound className="size-3.5" />{t.owner || "Sin responsable"}</p></div>
              <div><p className="text-xs text-muted-foreground">Fecha límite</p><p className={cn("mt-1 flex items-center gap-1.5", t.overdue && "text-destructive")}><Clock3 className="size-3.5" />{fmtDateTime(t.due_at_utc)}</p></div>
            </div>
            <div className="space-y-6 p-6">
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => setEdit(true)}><Pencil /> Editar</Button>
                {cfg?.google?.enabled && t.due_at_utc && <Button size="sm" variant="outline" disabled={sync.isPending} onClick={() => sync.mutate()}><CalendarClock /> Publicar en Google Calendar</Button>}
              </div>

              {t.kind === "pregunta" && t.status !== "completada" && t.status !== "cancelada" && (
                <section className="rounded-xl border border-blue-500/25 bg-blue-500/5 p-4">
                  <p className="text-sm font-medium">Registrar respuesta del solicitante</p>
                  <p className="mb-2 text-xs text-muted-foreground">Así el Agente 4 sabe que la pregunta se resolvió: completa la tarea, confirma el campo de la ficha y resuelve su recordatorio.</p>
                  <Textarea value={answer} onChange={(e) => setAnswer(e.target.value)} rows={3} placeholder="Respuesta recibida…" />
                  <Button size="sm" className="mt-2" disabled={answer.trim().length < 2 || addAnswer.isPending} onClick={() => addAnswer.mutate()}><CheckCircle2 /> Guardar respuesta</Button>
                </section>
              )}
              {t.answer && <section><p className="text-xs font-medium text-muted-foreground">Respuesta registrada</p><p className="mt-1 rounded-lg bg-muted p-3 text-sm">{t.answer}</p></section>}

              <section>
                <p className="mb-2 text-sm font-medium">Cambiar estado</p>
                {transitions.length === 0 ? <p className="text-xs text-muted-foreground">Sin transiciones disponibles desde «{STATUS_LABEL[t.status]}».</p> : (
                  <div className="grid gap-2 sm:grid-cols-[180px_1fr_auto]">
                    <NativeSelect value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
                      <option value="">Seleccionar…</option>
                      {transitions.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
                    </NativeSelect>
                    <Input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Motivo / evidencia (obligatorio al bloquear o reabrir)" />
                    <Button disabled={!newStatus || status.isPending} onClick={() => status.mutate()}>Aplicar</Button>
                  </div>
                )}
                {(t.kind === "pregunta" || t.kind === "revision_ficha") && <p className="mt-2 text-[11px] text-muted-foreground">{t.kind === "pregunta" ? "Las preguntas se completan registrando la respuesta." : "La revisión se completa aprobando la ficha del proyecto."}</p>}
              </section>

              <section>
                <p className="mb-2 text-sm font-medium">Seguimiento (calendario propio)</p>
                {t.events.length === 0 ? <p className="text-xs text-muted-foreground">Sin recordatorios. El Agente 4 propondrá uno en la próxima revisión.</p> : (
                  <ul className="space-y-1.5">{t.events.map((e) => <li key={e.id} className="flex items-center justify-between rounded-lg border px-3 py-2 text-sm"><span className="flex items-center gap-2"><CalendarClock className="size-3.5 text-muted-foreground" />{fmtDateTime(e.start_utc)}</span><Badge variant={e.status === "programado" ? "default" : "muted"}>{e.status}</Badge></li>)}</ul>
                )}
                {t.google && <p className="mt-2 text-xs text-muted-foreground">Google Calendar: {t.google.sync_status}{t.google.last_error ? ` · ${t.google.last_error}` : ""}</p>}
                <p className="mt-2 text-[11px] text-muted-foreground">Un evento de calendario nunca confirma que la tarea se completó.</p>
              </section>

              <section>
                <p className="mb-3 text-sm font-medium">Historial de cambios</p>
                <ol className="relative space-y-4 border-l pl-5">
                  {t.history.map((h, i) => (
                    <li key={i} className="relative">
                      <span className="absolute -left-[25px] top-1 size-2.5 rounded-full border-2 border-background bg-primary" />
                      <p className="text-sm"><span className="font-medium">{h.by}</span> {h.from ? <>cambió de <b>{STATUS_LABEL[h.from]}</b> a <b>{STATUS_LABEL[h.to]}</b></> : <>creó la tarea</>}</p>
                      <p className="text-xs text-muted-foreground">{fmtDateTime(h.at)} · origen {h.source}{h.reason ? ` · ${h.reason}` : ""}</p>
                    </li>
                  ))}
                </ol>
              </section>

              <section>
                <p className="mb-2 flex items-center gap-2 text-sm font-medium"><MessageSquare className="size-4" /> Comentarios</p>
                <div className="space-y-2">
                  {t.comments.map((c) => <div key={c.id} className="rounded-lg bg-muted/60 p-3"><p className="text-xs"><b>{c.author}</b> · <span className="text-muted-foreground">{fmtDateTime(c.at)}</span></p><p className="mt-1 whitespace-pre-line text-sm">{c.body}</p></div>)}
                  {t.comments.length === 0 && <p className="text-xs text-muted-foreground">Sin comentarios.</p>}
                </div>
                <div className="mt-3 flex gap-2">
                  <Input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Escribir un comentario…" onKeyDown={(e) => e.key === "Enter" && comment.trim() && addComment.mutate()} />
                  <Button size="icon" disabled={!comment.trim() || addComment.isPending} onClick={() => addComment.mutate()}><Send /></Button>
                </div>
              </section>
            </div>
            {edit && <TaskFormDialog open={edit} onOpenChange={setEdit} task={t} />}
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
