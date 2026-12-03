import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Download, ScrollText, Search } from "lucide-react";
import { api, withAccess } from "@/lib/api";
import type { Run } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { AgentAvatar, EmptyState, ErrorState, OutcomeBadge, PageHeader } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";

const COMPONENTS = ["agente_1_interpretacion", "agente_2_validacion", "agente_3_especificacion", "agente_4_seguimiento", "orquestador", "servicio_solicitudes", "servicio_tareas", "revision_humana", "calendario_ics", "google_calendar", "impacto"];

export default function Audit() {
  const [agent, setAgent] = useState("");
  const [outcome, setOutcome] = useState("");
  const [qtext, setQ] = useState("");
  const [corr, setCorr] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const params = new URLSearchParams({ limit: "1000", ...(agent && { agent }), ...(outcome && { outcome }), ...(qtext && { q: qtext }), ...(corr && { correlation_id: corr }) });
  const q = useQuery({ queryKey: ["audit", params.toString()], queryFn: () => api.get<Run[]>(`/api/audit?${params}`) });
  return (
    <>
      <PageHeader title="Bitácora" description="Ejecuciones reales registradas: fecha (UTC, mostrada en hora de Guatemala), agente, entrada y salida redactadas, herramientas, duración, resultado y errores."
        actions={<Button variant="outline" asChild><a href={withAccess("/api/audit.csv")}><Download /> Exportar CSV</a></Button>} />
      <Card>
        <div className="grid gap-2 border-b p-3 md:grid-cols-[1fr_220px_180px_220px]">
          <div className="relative"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={qtext} onChange={(e) => setQ(e.target.value)} placeholder="Buscar en entradas y salidas" className="pl-9" /></div>
          <NativeSelect value={agent} onChange={(e) => setAgent(e.target.value)}><option value="">Todos los componentes</option>{COMPONENTS.map((c) => <option key={c} value={c}>{c}</option>)}</NativeSelect>
          <NativeSelect value={outcome} onChange={(e) => setOutcome(e.target.value)}><option value="">Todos los resultados</option>{["ok", "denegado", "escalado", "info_incompleta", "error"].map((o) => <option key={o} value={o}>{o}</option>)}</NativeSelect>
          <Input value={corr} onChange={(e) => setCorr(e.target.value.trim())} placeholder="ID de correlación" className="font-mono text-xs" />
        </div>
        <CardContent className="p-0">
          {q.isLoading ? <div className="space-y-2 p-4">{[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-10" />)}</div>
            : q.error ? <div className="p-4"><ErrorState error={q.error} onRetry={() => q.refetch()} /></div>
            : q.data!.length === 0 ? <div className="p-6"><EmptyState icon={ScrollText} title="Sin registros" description="Ajuste los filtros o ejecute agentes." /></div>
            : (
              <Table>
                <TableHeader><TableRow><TableHead className="w-8"></TableHead><TableHead>Fecha</TableHead><TableHead>Componente</TableHead><TableHead>Acción</TableHead><TableHead>Resultado</TableHead><TableHead>Herramientas</TableHead><TableHead className="text-right">Duración</TableHead></TableRow></TableHeader>
                <TableBody>{q.data!.map((r) => (
                  <Fragment key={r.id}>
                    <TableRow className="cursor-pointer" onClick={() => setOpen(open === r.id ? null : r.id)}>
                      <TableCell>{open === r.id ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4 text-muted-foreground" />}</TableCell>
                      <TableCell className="whitespace-nowrap text-xs">{fmtDateTime(r.started_at)}</TableCell>
                      <TableCell><div className="flex items-center gap-2">{r.agent.startsWith("agente") && <AgentAvatar name={r.agent} size="sm" />}<span className="text-xs">{r.agent}</span></div></TableCell>
                      <TableCell className="text-xs">{r.action}</TableCell>
                      <TableCell><OutcomeBadge outcome={r.outcome} /></TableCell>
                      <TableCell className="max-w-xs truncate text-[11px] text-muted-foreground">{r.tools.join(", ")}</TableCell>
                      <TableCell className="text-right text-xs tabular-nums">{r.duration_ms == null ? "—" : `${r.duration_ms.toFixed(0)} ms`}</TableCell>
                    </TableRow>
                    {open === r.id && (
                      <TableRow className="bg-muted/30 hover:bg-muted/30"><TableCell colSpan={7}>
                        <div className="grid gap-3 py-2 text-xs md:grid-cols-2">
                          <div><p className="mb-1 font-medium">Entrada (redactada)</p><pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md border bg-card p-2 font-mono text-[11px]">{r.input || "—"}</pre></div>
                          <div><p className="mb-1 font-medium">Salida (redactada)</p><pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md border bg-card p-2 font-mono text-[11px]">{r.output || "—"}</pre></div>
                          {r.error && <div className="md:col-span-2"><p className="mb-1 font-medium text-destructive">Error</p><pre className="whitespace-pre-wrap rounded-md border border-destructive/30 bg-destructive/5 p-2 font-mono text-[11px]">{r.error}</pre></div>}
                          <p className="font-mono text-[11px] text-muted-foreground md:col-span-2">correlación {r.correlation_id} · <button className="text-primary underline" onClick={(e) => { e.stopPropagation(); setCorr(r.correlation_id); }}>ver toda la ejecución</button></p>
                        </div>
                      </TableCell></TableRow>
                    )}
                  </Fragment>
                ))}</TableBody>
              </Table>
            )}
        </CardContent>
      </Card>
    </>
  );
}
