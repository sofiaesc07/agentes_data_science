import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { DndContext, DragOverlay, PointerSensor, useDraggable, useDroppable, useSensor, useSensors, type DragEndEvent } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { toast } from "sonner";
import { CalendarClock, KanbanSquare, List, MessageCircleQuestion, Plus, Search, UserRound } from "lucide-react";
import { api } from "@/lib/api";
import type { Project, Status, Task } from "@/lib/types";
import { KANBAN_COLUMNS, KIND_LABEL, STATUS_DOT, STATUS_LABEL } from "@/lib/constants";
import { cn, fmtDate, fmtDateTime } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, NativeSelect } from "@/components/ui/input";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, PageHeader, PriorityBadge, StatusBadge } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";
import { TaskFormDialog, TaskPanel } from "@/components/task-dialogs";

const NEEDS_REASON = new Set(["bloqueada"]);

function TaskCard({ t, onOpen, overlay }: { t: Task; onOpen?: () => void; overlay?: boolean }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: t.id, data: t, disabled: overlay });
  return (
    <div ref={setNodeRef} style={{ transform: CSS.Translate.toString(transform) }} {...listeners} {...attributes}
      onClick={onOpen}
      className={cn("group cursor-grab rounded-lg border bg-card p-3 shadow-[0_1px_2px_rgba(16,24,40,0.05)] transition hover:border-primary/40 hover:shadow-md active:cursor-grabbing", isDragging && "opacity-30", overlay && "rotate-2 shadow-xl")}>
      <div className="mb-2 flex items-center gap-1.5">
        <Badge variant={t.kind === "pregunta" ? "default" : t.kind === "revision_ficha" ? "warning" : "secondary"} className="text-[10px]">{t.kind === "pregunta" && <MessageCircleQuestion className="size-3" />}{KIND_LABEL[t.kind]}</Badge>
        {t.overdue && <Badge variant="destructive" className="text-[10px]">Atrasada</Badge>}
      </div>
      <p className="line-clamp-3 text-[13px] font-medium leading-snug">{t.title}</p>
      {t.project && <p className="mt-1 truncate text-[11px] text-muted-foreground">{t.project}</p>}
      <div className="mt-3 flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
        <span className={cn("flex items-center gap-1 truncate", !t.owner && "text-amber-600")}><UserRound className="size-3" />{t.owner ?? "Sin responsable"}</span>
        {t.due_at_utc && <span className={cn("flex shrink-0 items-center gap-1", t.overdue && "font-medium text-destructive")}><CalendarClock className="size-3" />{fmtDate(t.due_at_utc)}</span>}
      </div>
    </div>
  );
}

function Column({ status, tasks, onOpen }: { status: Status; tasks: Task[]; onOpen: (id: string) => void }) {
  const { setNodeRef, isOver } = useDroppable({ id: status });
  return (
    <div className="flex min-w-[220px] flex-1 flex-col">
      <div className="mb-2 flex items-center gap-2 px-1">
        <span className={cn("size-2 rounded-full", STATUS_DOT[status])} />
        <p className="text-sm font-medium">{STATUS_LABEL[status]}</p>
        <span className="rounded-full bg-muted px-1.5 text-[11px] tabular-nums text-muted-foreground">{tasks.length}</span>
      </div>
      <div ref={setNodeRef} className={cn("flex min-h-[420px] flex-1 flex-col gap-2 rounded-xl border border-transparent bg-muted/50 p-2 transition-colors", isOver && "border-primary/40 bg-primary/5")}>
        {tasks.map((t) => <TaskCard key={t.id} t={t} onOpen={() => onOpen(t.id)} />)}
        {tasks.length === 0 && <p className="py-8 text-center text-xs text-muted-foreground">Arrastre tareas aquí</p>}
      </div>
    </div>
  );
}

export default function Board() {
  const qc = useQueryClient();
  const [sp, setSp] = useSearchParams();
  const taskId = sp.get("tarea");
  const view = sp.get("vista") ?? "tablero";
  const [project, setProject] = useState("");
  const [kind, setKind] = useState("");
  const [qtext, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const [dragging, setDragging] = useState<Task | null>(null);
  const [pendingMove, setPendingMove] = useState<{ t: Task; to: Status } | null>(null);
  const [reason, setReason] = useState("");
  const q = useQuery({ queryKey: ["tasks"], queryFn: () => api.get<Task[]>("/api/tasks") });
  const { data: projects } = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));
  const filtered = useMemo(() => (q.data ?? []).filter((t) => (!project || t.request_id === project) && (!kind || t.kind === kind) && (!qtext || `${t.title} ${t.owner ?? ""}`.toLowerCase().includes(qtext.toLowerCase()))), [q.data, project, kind, qtext]);

  const move = useMutation({
    mutationFn: ({ t, to, reason }: { t: Task; to: Status; reason: string }) => api.post<Task>(`/api/tasks/${t.id}/status`, { new_status: to, revision: t.revision, reason }),
    onMutate: async ({ t, to }) => {
      await qc.cancelQueries({ queryKey: ["tasks"] });
      const prev = qc.getQueryData<Task[]>(["tasks"]);
      qc.setQueryData<Task[]>(["tasks"], (old) => old?.map((x) => (x.id === t.id ? { ...x, status: to } : x)));
      return { prev };
    },
    onError: (e: Error, _v, ctx) => { if (ctx?.prev) qc.setQueryData(["tasks"], ctx.prev); toast.error(e.message); },
    onSuccess: (t) => toast.success(`«${t.title.slice(0, 40)}» → ${STATUS_LABEL[t.status]}`, { description: "Guardado en la base y registrado en el historial." }),
    onSettled: () => qc.invalidateQueries(),
  });

  const onDragEnd = (e: DragEndEvent) => {
    setDragging(null);
    const t = e.active.data.current as Task;
    const to = e.over?.id as Status | undefined;
    if (!t || !to || to === t.status) return;
    if (NEEDS_REASON.has(to) || t.status === "completada") { setPendingMove({ t, to }); setReason(""); return; }
    move.mutate({ t, to, reason: "" });
  };

  const open = (id: string) => setSp((s) => { s.set("tarea", id); return s; });
  return (
    <>
      <PageHeader title="Tablero" description="Mueva las tareas entre columnas: el backend valida la transición, guarda el estado y lo audita. El Agente 4 lee estos estados reales."
        actions={<>
          <div className="flex rounded-lg border bg-card p-0.5">
            <Button size="sm" variant={view === "tablero" ? "secondary" : "ghost"} onClick={() => setSp({ vista: "tablero" })}><KanbanSquare /> Tablero</Button>
            <Button size="sm" variant={view === "lista" ? "secondary" : "ghost"} onClick={() => setSp({ vista: "lista" })}><List /> Lista</Button>
          </div>
          <Button onClick={() => setCreating(true)}><Plus /> Nueva tarea</Button>
        </>} />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={qtext} onChange={(e) => setQ(e.target.value)} placeholder="Filtrar por título o responsable" className="pl-9" /></div>
        <NativeSelect value={project} onChange={(e) => setProject(e.target.value)} className="sm:w-64"><option value="">Todos los proyectos</option>{projects?.map((p) => <option key={p.id} value={p.id}>{p.case_id ? `${p.case_id} · ` : ""}{p.title || "(sin título)"}</option>)}</NativeSelect>
        <NativeSelect value={kind} onChange={(e) => setKind(e.target.value)} className="sm:w-48"><option value="">Todos los tipos</option>{Object.entries(KIND_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</NativeSelect>
      </div>
      {q.isLoading ? <div className="flex gap-4">{KANBAN_COLUMNS.map((c) => <Skeleton key={c} className="h-[460px] flex-1 rounded-xl" />)}</div>
        : q.error ? <ErrorState error={q.error} onRetry={() => q.refetch()} />
        : (q.data ?? []).length === 0 ? <EmptyState icon={KanbanSquare} title="No hay tareas" description="Procese un proyecto y apruebe los pendientes del Agente 4, o cree una tarea manual." action={<Button onClick={() => setCreating(true)}><Plus /> Nueva tarea</Button>} />
        : view === "tablero" ? (
          <DndContext sensors={sensors} onDragStart={(e) => setDragging(e.active.data.current as Task)} onDragEnd={onDragEnd} onDragCancel={() => setDragging(null)}>
            <div className="flex gap-4 overflow-x-auto pb-4">
              {KANBAN_COLUMNS.map((s) => <Column key={s} status={s} tasks={filtered.filter((t) => t.status === s)} onOpen={open} />)}
            </div>
            <DragOverlay>{dragging && <TaskCard t={dragging} overlay />}</DragOverlay>
          </DndContext>
        ) : (
          <Card><CardContent className="p-0"><Table>
            <TableHeader><TableRow><TableHead>Tarea</TableHead><TableHead>Proyecto</TableHead><TableHead>Estado</TableHead><TableHead>Prioridad</TableHead><TableHead>Responsable</TableHead><TableHead>Fecha límite</TableHead></TableRow></TableHeader>
            <TableBody>{filtered.map((t) => <TableRow key={t.id} className="cursor-pointer" onClick={() => open(t.id)}><TableCell className="max-w-md"><p className="truncate text-sm font-medium">{t.title}</p><p className="text-xs text-muted-foreground">{KIND_LABEL[t.kind]}</p></TableCell><TableCell className="text-xs text-muted-foreground">{t.project ?? "—"}</TableCell><TableCell><StatusBadge status={t.status} /></TableCell><TableCell><PriorityBadge priority={t.priority} /></TableCell><TableCell className="text-sm">{t.owner ?? <span className="text-amber-600">—</span>}</TableCell><TableCell className={cn("text-xs", t.overdue && "font-medium text-destructive")}>{fmtDateTime(t.due_at_utc)}</TableCell></TableRow>)}</TableBody>
          </Table></CardContent></Card>
        )}
      {(q.data ?? []).some((t) => t.status === "cancelada") && view === "tablero" && <p className="mt-2 text-xs text-muted-foreground">Las tareas canceladas no se muestran en el tablero; véalas en la vista Lista.</p>}

      <Dialog open={!!pendingMove} onOpenChange={(o) => !o && setPendingMove(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Motivo requerido</DialogTitle><DialogDescription>Mover a «{pendingMove && STATUS_LABEL[pendingMove.to]}» requiere un motivo o evidencia; queda en el historial.</DialogDescription></DialogHeader>
          <Input autoFocus value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Motivo…" />
          <DialogFooter><Button variant="outline" onClick={() => setPendingMove(null)}>Cancelar</Button><Button disabled={!reason.trim()} onClick={() => { move.mutate({ ...pendingMove!, reason }); setPendingMove(null); }}>Mover</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <TaskPanel taskId={taskId} onOpenChange={(o) => !o && setSp((s) => { s.delete("tarea"); return s; })} />
      {creating && <TaskFormDialog open={creating} onOpenChange={setCreating} />}
    </>
  );
}
