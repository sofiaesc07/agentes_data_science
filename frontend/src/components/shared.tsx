import * as React from "react";
import { AlertTriangle, Bot, Inbox, Loader2, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { AGENT_META, OUTCOME_VARIANT, STATUS_DOT, STATUS_LABEL } from "@/lib/constants";
import type { Status } from "@/lib/types";
import { cn } from "@/lib/utils";

export function StatusBadge({ status, className }: { status: Status; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border bg-card px-2 py-0.5 text-[11px] font-medium", className)}>
      <span className={cn("size-1.5 rounded-full", STATUS_DOT[status])} />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function PriorityBadge({ priority }: { priority: string }) {
  const v = priority === "critica" ? "destructive" : priority === "alta" ? "warning" : priority === "baja" ? "muted" : "secondary";
  return <Badge variant={v as any} className="capitalize">{priority === "critica" ? "crítica" : priority}</Badge>;
}

export function OutcomeBadge({ outcome }: { outcome: string }) {
  return <Badge variant={OUTCOME_VARIANT[outcome] ?? "secondary"}>{outcome.replace("_", " ")}</Badge>;
}

export function AgentAvatar({ name, size = "md" }: { name: string; size?: "sm" | "md" | "lg" }) {
  const m = AGENT_META[name];
  const n = name.match(/agente_(\d)/)?.[1];
  const s = size === "lg" ? "size-12 text-base" : size === "sm" ? "size-7 text-[11px]" : "size-9 text-sm";
  if (!m) return <div className={cn("grid place-items-center rounded-lg bg-muted text-muted-foreground", s)}><Bot className="size-4" /></div>;
  return <div className={cn("grid shrink-0 place-items-center rounded-lg bg-gradient-to-br font-semibold text-white shadow-sm", m.color, s)}>A{n}</div>;
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({ label, value, icon: Icon, hint, tone = "blue" }: { label: string; value: React.ReactNode; icon: React.ElementType; hint?: string; tone?: "blue" | "green" | "amber" | "red" | "violet" }) {
  const tones = { blue: "bg-blue-500/10 text-blue-600 dark:text-blue-400", green: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400", amber: "bg-amber-500/10 text-amber-600 dark:text-amber-400", red: "bg-red-500/10 text-red-600 dark:text-red-400", violet: "bg-violet-500/10 text-violet-600 dark:text-violet-400" };
  return (
    <Card className="p-5 transition-shadow hover:shadow-md">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-muted-foreground">{label}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums">{value}</p>
          {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
        </div>
        <div className={cn("grid size-9 place-items-center rounded-lg", tones[tone])}><Icon className="size-4" /></div>
      </div>
    </Card>
  );
}

export function EmptyState({ title, description, action, icon: Icon = Inbox }: { title: string; description?: string; action?: React.ReactNode; icon?: React.ElementType }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed px-6 py-12 text-center">
      <div className="grid size-11 place-items-center rounded-full bg-muted text-muted-foreground"><Icon className="size-5" /></div>
      <p className="mt-3 text-sm font-medium">{title}</p>
      {description && <p className="mt-1 max-w-sm text-xs text-muted-foreground">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-destructive" />
      <div className="flex-1">
        <p className="font-medium text-destructive">No se pudo cargar la información</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{(error as Error)?.message ?? String(error)}</p>
      </div>
      {onRetry && <Button size="sm" variant="outline" onClick={onRetry}><RefreshCw /> Reintentar</Button>}
    </div>
  );
}

export function LoadingGrid({ n = 4 }: { n?: number }) {
  return <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{Array.from({ length: n }).map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}</div>;
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("size-4 animate-spin", className)} />;
}

export function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <div className="grid gap-1.5">
      <span className="text-xs font-medium text-muted-foreground">{label}</span>
      {children}
      {hint && <span className="text-[11px] text-muted-foreground">{hint}</span>}
    </div>
  );
}
