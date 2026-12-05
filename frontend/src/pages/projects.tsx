import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { FileText, FolderKanban, Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import type { Project } from "@/lib/types";
import { PROJECT_STATUS } from "@/lib/constants";
import { fmtDate, gtToUtcIso } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, Field, PageHeader, Spinner } from "@/components/shared";
import { Skeleton } from "@/components/ui/skeleton";
import { useInvalidateAll } from "@/components/task-dialogs";

export function NewProjectDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const nav = useNavigate();
  const inv = useInvalidateAll();
  const { data: samples } = useQuery({ queryKey: ["samples"], queryFn: () => api.get<{ id: string; preview: string[] }[]>("/api/samples"), enabled: open });
  const [f, setF] = useState({ raw_text: "", case_id: "", channel: "correo", date: "", time: "08:00", is_evaluation: false });
  const [transcribing, setTranscribing] = useState(false);
  const transcribe = async (file: File | undefined) => {
    if (!file) return;
    setTranscribing(true);
    try {
      const data = await new Promise<string>((ok, fail) => {
        const reader = new FileReader();
        reader.onload = () => ok(String(reader.result).split(",")[1] ?? "");
        reader.onerror = () => fail(reader.error);
        reader.readAsDataURL(file);
      });
      const out = await api.post<{ text: string }>("/api/transcribe", { format: file.name.split(".").pop()?.toLowerCase() ?? "", data });
      setF((x) => ({ ...x, raw_text: out.text, channel: "reunion" }));
      toast.success("Transcripción lista. Revísela antes de registrar.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setTranscribing(false);
    }
  };
  const loadSample = async (id: string) => {
    if (!id) return;
    const s = await api.get<{ id: string; text: string }>(`/api/samples/${id}`);
    setF((x) => ({ ...x, raw_text: s.text, case_id: s.id }));
  };
  const m = useMutation({
    mutationFn: () => api.post<Project>("/api/projects", { raw_text: f.raw_text, case_id: f.case_id || null, channel: f.channel, is_evaluation: f.is_evaluation, received_at_utc: f.date ? gtToUtcIso(f.date, f.time) : null }),
    onSuccess: (p) => { toast.success("Proyecto registrado"); inv(); onOpenChange(false); nav(`/proyectos/${p.id}`); },
    onError: (e: Error) => toast.error(e.message),
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>Nuevo proyecto</DialogTitle><DialogDescription>Pegue la solicitud de negocio (correo, transcripción o documento) o cargue un ejemplo. Anonimice nombres, montos y clientes.</DialogDescription></DialogHeader>
        <div className="grid gap-3">
          <Field label="Cargar ejemplo">
            <NativeSelect defaultValue="" onChange={(e) => loadSample(e.target.value)}><option value="">— Escribir o pegar texto —</option>{samples?.map((s) => <option key={s.id} value={s.id}>{s.id} · {s.preview.find((l) => l.startsWith("Asunto") || l.startsWith("Título") || l.startsWith("Reunión"))?.replace(/^(Asunto|Título):\s*/, "") ?? ""}</option>)}</NativeSelect>
          </Field>
          <Field label="O subir una grabación sin transcribir">
            <div className="flex items-center gap-3"><Input type="file" accept=".wav,.mp3,.m4a,.ogg,.webm,.flac,.aac" disabled={transcribing} onChange={(e) => transcribe(e.target.files?.[0])} />{transcribing && <span className="flex shrink-0 items-center gap-2 text-xs text-muted-foreground"><Spinner /> Transcribiendo…</span>}</div>
          </Field>
          <Field label="Solicitud *"><Textarea rows={10} value={f.raw_text} onChange={(e) => setF({ ...f, raw_text: e.target.value })} className="font-mono text-xs" /></Field>
          <div className="grid gap-3 sm:grid-cols-4">
            <Field label="ID de caso"><Input value={f.case_id} onChange={(e) => setF({ ...f, case_id: e.target.value })} placeholder="SOL-01" /></Field>
            <Field label="Canal"><NativeSelect value={f.channel} onChange={(e) => setF({ ...f, channel: e.target.value })}><option value="correo">Correo</option><option value="reunion">Reunión</option><option value="documento">Documento</option></NativeSelect></Field>
            <Field label="Recibida (GT)"><Input type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field>
            <Field label="Hora"><Input type="time" value={f.time} onChange={(e) => setF({ ...f, time: e.target.value })} /></Field>
          </div>
          <label className="flex items-center gap-3 rounded-lg border p-3 text-sm"><Switch checked={f.is_evaluation} onCheckedChange={(v) => setF({ ...f, is_evaluation: v })} /><span><b className="font-medium">Proyecto de evaluación</b><span className="block text-xs text-muted-foreground">Cuenta para la medición de impacto (tiempo, rondas, cobertura, recordatorios).</span></span></label>
        </div>
        <DialogFooter><Button variant="outline" onClick={() => onOpenChange(false)}>Cancelar</Button><Button disabled={f.raw_text.trim().length < 20 || m.isPending} onClick={() => m.mutate()}>{m.isPending && <Spinner />} Registrar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function Projects() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const [qtext, setQ] = useState("");
  const [status, setStatus] = useState("");
  const q = useQuery({ queryKey: ["projects"], queryFn: () => api.get<Project[]>("/api/projects") });
  const rows = useMemo(() => (q.data ?? []).filter((p) => (!status || p.status === status) && (!qtext || `${p.case_id} ${p.title} ${p.requester}`.toLowerCase().includes(qtext.toLowerCase()))), [q.data, qtext, status]);
  const open = sp.get("nuevo") === "1";
  return (
    <>
      <PageHeader title="Proyectos" description="Cada proyecto nace de una solicitud de negocio y contiene su ficha técnica, sus tareas de seguimiento y sus rondas de aclaración."
        actions={<Button onClick={() => setSp({ nuevo: "1" })}><Plus /> Nuevo proyecto</Button>} />
      <Card>
        <div className="flex flex-col gap-2 border-b p-3 sm:flex-row">
          <div className="relative flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" /><Input value={qtext} onChange={(e) => setQ(e.target.value)} placeholder="Buscar por ID, título o solicitante" className="pl-9" /></div>
          <NativeSelect value={status} onChange={(e) => setStatus(e.target.value)} className="sm:w-48"><option value="">Todos los estados</option>{Object.entries(PROJECT_STATUS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</NativeSelect>
        </div>
        <CardContent className="p-0">
          {q.isLoading ? <div className="space-y-2 p-4">{[1, 2, 3].map((i) => <Skeleton key={i} className="h-12" />)}</div>
            : q.error ? <div className="p-4"><ErrorState error={q.error} onRetry={() => q.refetch()} /></div>
            : rows.length === 0 ? <div className="p-6"><EmptyState icon={FolderKanban} title={q.data!.length ? "Sin resultados" : "Aún no hay proyectos"} description={q.data!.length ? "Ajuste los filtros." : "Registre una solicitud de negocio para empezar."} action={!q.data!.length && <Button onClick={() => setSp({ nuevo: "1" })}><Plus /> Nuevo proyecto</Button>} /></div>
            : (
              <Table>
                <TableHeader><TableRow><TableHead>Proyecto</TableHead><TableHead>Solicitante</TableHead><TableHead>Estado</TableHead><TableHead>Cobertura</TableHead><TableHead>Tareas</TableHead><TableHead>Recibida</TableHead></TableRow></TableHeader>
                <TableBody>{rows.map((p) => (
                  <TableRow key={p.id} className="cursor-pointer" onClick={() => nav(`/proyectos/${p.id}`)}>
                    <TableCell><div className="flex items-center gap-3"><div className="grid size-8 place-items-center rounded-lg bg-primary/10 text-primary"><FileText className="size-4" /></div><div><p className="font-medium">{p.title || "(sin título)"}</p><p className="text-xs text-muted-foreground">{p.case_id ?? p.id.slice(0, 8)}{p.is_evaluation && " · evaluación"}</p></div></div></TableCell>
                    <TableCell className="max-w-48 truncate text-sm text-muted-foreground">{p.requester || "—"}</TableCell>
                    <TableCell><Badge variant={PROJECT_STATUS[p.status]?.variant}>{PROJECT_STATUS[p.status]?.label ?? p.status}</Badge></TableCell>
                    <TableCell>{p.coverage_pct == null ? <span className="text-xs text-muted-foreground">Sin procesar</span> : <div className="flex items-center gap-2"><div className="h-1.5 w-20 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary" style={{ width: `${p.coverage_pct}%` }} /></div><span className="text-xs tabular-nums">{p.coverage_pct}%</span></div>}</TableCell>
                    <TableCell className="text-sm tabular-nums">{p.tasks_open}/{p.tasks_total}{!!p.tasks_overdue && <Badge variant="destructive" className="ml-2">{p.tasks_overdue} atrasadas</Badge>}</TableCell>
                    <TableCell className="text-xs text-muted-foreground">{fmtDate(p.received_at_utc)}</TableCell>
                  </TableRow>))}</TableBody>
              </Table>
            )}
        </CardContent>
      </Card>
      <NewProjectDialog open={open} onOpenChange={(o) => !o && setSp({})} />
    </>
  );
}
