import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { AlertTriangle, CalendarCheck2, ChevronLeft, ChevronRight, Download, Flag, Link2Off, RefreshCw } from "lucide-react";
import { api, withAccess } from "@/lib/api";
import type { CalEvent } from "@/lib/types";
import { cn, fmtTime, localDay } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ErrorState, PageHeader, StatusBadge } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";

const WD = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

export default function CalendarPage() {
  const nav = useNavigate();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["calendar"], queryFn: () => api.get<any>("/api/calendar") });
  const sync = useMutation({
    mutationFn: () => api.post<any>("/api/calendar/google/sync"),
    onSuccess: (r) => { (r.errors > 0 ? toast.error : toast.success)(`Google Calendar: ${r.created} creados, ${r.updated} actualizados, ${r.removed} retirados${r.errors > 0 ? `, ${r.errors} con error` : ""}.`, { description: r.messages?.[0] }); qc.invalidateQueries(); },
    onError: (e: Error) => toast.error(e.message),
  });
  const today = localDay(new Date().toISOString());
  const [cursor, setCursor] = useState(() => { const [y, m] = today.split("-").map(Number); return { y, m }; });
  const [selected, setSelected] = useState(today);
  const byDay = useMemo(() => {
    const map: Record<string, { events: CalEvent[]; deadlines: any[] }> = {};
    (q.data?.events ?? []).forEach((e: CalEvent) => { const d = localDay(e.start_utc); (map[d] ??= { events: [], deadlines: [] }).events.push(e); });
    (q.data?.deadlines ?? []).forEach((t: any) => { const d = localDay(t.due_at_utc); (map[d] ??= { events: [], deadlines: [] }).deadlines.push(t); });
    return map;
  }, [q.data]);
  const first = new Date(Date.UTC(cursor.y, cursor.m - 1, 1));
  const offset = (first.getUTCDay() + 6) % 7;
  const daysInMonth = new Date(Date.UTC(cursor.y, cursor.m, 0)).getUTCDate();
  const cells = Array.from({ length: Math.ceil((offset + daysInMonth) / 7) * 7 }, (_, i) => {
    const d = i - offset + 1;
    return d >= 1 && d <= daysInMonth ? `${cursor.y}-${String(cursor.m).padStart(2, "0")}-${String(d).padStart(2, "0")}` : null;
  });
  const monthName = new Intl.DateTimeFormat("es", { month: "long", year: "numeric", timeZone: "UTC" }).format(first);
  const shift = (n: number) => setCursor(({ y, m }) => { const t = m + n; return { y: y + Math.floor((t - 1) / 12), m: ((t - 1) % 12 + 12) % 12 + 1 }; });
  const sel = byDay[selected] ?? { events: [], deadlines: [] };
  const g = q.data?.google;
  return (
    <>
      <PageHeader title="Calendario" description="Recordatorios del calendario propio (propuestos por el Agente 4 y aprobados por una persona) y fechas límite de las tareas."
        actions={<Button variant="outline" asChild><a href={withAccess("/api/calendar.ics")}><Download /> Exportar .ics</a></Button>} />
      {q.isLoading ? <Skeleton className="h-[560px] rounded-xl" /> : q.error ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : (
        <div className="grid gap-6 xl:grid-cols-[1fr_340px]">
          <Card>
            <div className="flex items-center justify-between border-b px-5 py-3">
              <p className="text-sm font-semibold first-letter:uppercase">{monthName}</p>
              <div className="flex gap-1"><Button size="icon" variant="ghost" onClick={() => shift(-1)}><ChevronLeft /></Button><Button size="sm" variant="outline" onClick={() => { const [y, m] = today.split("-").map(Number); setCursor({ y, m }); setSelected(today); }}>Hoy</Button><Button size="icon" variant="ghost" onClick={() => shift(1)}><ChevronRight /></Button></div>
            </div>
            <div className="grid grid-cols-7 border-b text-center text-[11px] font-medium text-muted-foreground">{WD.map((d) => <div key={d} className="py-2">{d}</div>)}</div>
            <div className="grid grid-cols-7">
              {cells.map((d, i) => {
                const info = d ? byDay[d] : undefined;
                const ev = info?.events.filter((e) => e.status === "programado") ?? [];
                return (
                  <button key={i} disabled={!d} onClick={() => d && setSelected(d)}
                    className={cn("min-h-24 border-b border-r p-1.5 text-left align-top transition-colors last:border-r-0 disabled:bg-muted/30", d && "hover:bg-accent/50", d === selected && "bg-primary/5 ring-1 ring-inset ring-primary/40")}>
                    {d && <>
                      <span className={cn("grid size-6 place-items-center rounded-full text-xs", d === today && "bg-primary font-semibold text-primary-foreground")}>{Number(d.slice(8))}</span>
                      <div className="mt-1 space-y-0.5">
                        {ev.slice(0, 2).map((e) => <div key={e.id} className="truncate rounded bg-blue-500/12 px-1 py-0.5 text-[10px] text-blue-700 dark:text-blue-300">{fmtTime(e.start_utc)} {e.title.replace(/^Seguimiento:\s*(Pregunta:\s*)?/, "")}</div>)}
                        {ev.length > 2 && <div className="px-1 text-[10px] text-muted-foreground">+{ev.length - 2} más</div>}
                        {info?.deadlines.slice(0, 1).map((t) => <div key={t.task_id} className={cn("flex items-center gap-1 truncate px-1 text-[10px]", t.overdue ? "text-destructive" : "text-muted-foreground")}><Flag className="size-2.5 shrink-0" />{info.deadlines.length} vence{info.deadlines.length > 1 ? "n" : ""}</div>)}
                      </div>
                    </>}
                  </button>
                );
              })}
            </div>
          </Card>
          <div className="space-y-4">
            <Card><CardHeader><CardTitle className="first-letter:uppercase">{new Intl.DateTimeFormat("es", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(selected + "T12:00:00Z"))}</CardTitle><CardDescription>Hora de Guatemala</CardDescription></CardHeader>
              <CardContent className="space-y-2">
                {sel.events.length === 0 && sel.deadlines.length === 0 && <p className="text-xs text-muted-foreground">Sin recordatorios ni fechas límite.</p>}
                {sel.events.map((e) => <button key={e.id} onClick={() => e.task_id && nav(`/tablero?tarea=${e.task_id}`)} className="w-full rounded-lg border p-2.5 text-left hover:bg-accent"><div className="flex items-center justify-between"><span className="text-xs font-medium">{fmtTime(e.start_utc)}–{fmtTime(e.end_utc)}</span><Badge variant={e.status === "programado" ? "default" : "muted"}>{e.status}</Badge></div><p className="mt-1 line-clamp-2 text-sm">{e.title}</p>{e.task_status && <div className="mt-1.5 flex items-center gap-1.5 text-[11px] text-muted-foreground">Tarea: <StatusBadge status={e.task_status as any} className="py-0" /></div>}</button>)}
                {sel.deadlines.map((t) => <button key={t.task_id} onClick={() => nav(`/tablero?tarea=${t.task_id}`)} className="flex w-full items-center gap-2 rounded-lg border border-dashed p-2.5 text-left text-sm hover:bg-accent"><Flag className={cn("size-3.5 shrink-0", t.overdue ? "text-destructive" : "text-muted-foreground")} /><span className="flex-1 truncate">{t.title}</span><StatusBadge status={t.status} className="py-0" /></button>)}
              </CardContent></Card>
            <Card><CardHeader><CardTitle>Calendario propio</CardTitle></CardHeader>
              <CardContent className="space-y-2 text-sm">
                <div className="flex justify-between"><span className="text-muted-foreground">Programados</span><b className="tabular-nums">{q.data.events.filter((e: CalEvent) => e.status === "programado").length}</b></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Conflictos de horario</span><b className={cn("tabular-nums", q.data.conflicts > 0 && "text-destructive")}>{q.data.conflicts}</b></div>
                <p className="flex gap-2 pt-1 text-xs text-muted-foreground"><CalendarCheck2 className="size-4 shrink-0" />L–V 08:00–17:00, sin almuerzo, bloques de 15 min, sin traslapes. Un evento nunca confirma que la tarea se completó.</p>
              </CardContent></Card>
            <Card><CardHeader className="flex-row items-center justify-between"><CardTitle>Google Calendar</CardTitle>{g.enabled && g.connected && <Badge variant="success">Conectado</Badge>}</CardHeader>
              <CardContent className="text-sm">
                {!g.enabled ? (
                  <div className="flex gap-2.5 rounded-lg bg-muted/60 p-3 text-xs"><Link2Off className="size-4 shrink-0 text-muted-foreground" /><div><p className="font-medium text-foreground">Sin conectar</p><p className="mt-0.5 text-muted-foreground">Active GOOGLE_CALENDAR_ENABLED y configure la cuenta de servicio (docs/GOOGLE_CALENDAR.md). Mientras tanto puede exportar el .ics.</p></div></div>
                ) : !g.connected ? (
                  <div className="flex gap-2.5 rounded-lg bg-amber-500/10 p-3 text-xs"><AlertTriangle className="size-4 shrink-0 text-amber-600" /><p>{g.mode === "service_account" ? "Falta la credencial de la cuenta de servicio (GOOGLE_SERVICE_ACCOUNT_JSON o _FILE)." : "Falta el token OAuth del usuario."}</p></div>
                ) : (
                  <div className="space-y-3">
                    <div className="grid grid-cols-3 gap-2 text-center">
                      <div className="rounded-lg bg-emerald-500/10 p-2"><p className="text-lg font-semibold tabular-nums text-emerald-700 dark:text-emerald-400">{g.synced}</p><p className="text-[10px] text-muted-foreground">sincronizados</p></div>
                      <div className="rounded-lg bg-muted p-2"><p className="text-lg font-semibold tabular-nums">{g.pending}</p><p className="text-[10px] text-muted-foreground">pendientes</p></div>
                      <div className={cn("rounded-lg p-2", g.errors ? "bg-destructive/10" : "bg-muted")}><p className={cn("text-lg font-semibold tabular-nums", g.errors > 0 && "text-destructive")}>{g.errors}</p><p className="text-[10px] text-muted-foreground">con error</p></div>
                    </div>
                    <Button className="w-full" variant="outline" disabled={sync.isPending} onClick={() => sync.mutate()}><RefreshCw className={cn(sync.isPending && "animate-spin")} /> Sincronizar ahora</Button>
                    <p className="text-[11px] text-muted-foreground">Los recordatorios aprobados se publican solos. Solo cuentan como sincronizados cuando Google confirma el evento. Si mueve o borra un evento en Google, el estado de la tarea no cambia.</p>
                    {q.data.events.filter((e: CalEvent) => e.google_last_error).slice(0, 3).map((e: CalEvent) => <p key={e.id} className="text-[11px] text-destructive">⚠ {e.google_last_error}</p>)}
                  </div>
                )}
              </CardContent></Card>
          </div>
        </div>
      )}
    </>
  );
}
