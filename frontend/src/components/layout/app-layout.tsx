import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bell, Bot, CalendarDays, ChevronDown, FolderKanban, LayoutDashboard, Menu, Moon, ScrollText, Search,
  BarChart3, Sun, KanbanSquare, UserRound, X, Sparkles, CalendarCheck,
} from "lucide-react";
import { api } from "@/lib/api";
import { useUser, setUser } from "@/hooks/use-user";
import { useTheme } from "@/hooks/use-theme";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverAnchor, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { cn, relative } from "@/lib/utils";

export function Logo({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("shrink-0 drop-shadow-sm", className)} aria-hidden>
      <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#3b82f6" /><stop offset="1" stopColor="#4f46e5" /></linearGradient></defs>
      <rect width="32" height="32" rx="9" fill="url(#lg)" />
      <path d="M21.5 10.2A8 8 0 1 0 21.5 21.8" fill="none" stroke="#fff" strokeWidth="2.8" strokeLinecap="round" />
      <path d="M13 16.2l2.6 2.6 5-5.2" fill="none" stroke="#bfdbfe" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/proyectos", label: "Proyectos", icon: FolderKanban },
  { to: "/tablero", label: "Tablero", icon: KanbanSquare },
  { to: "/agentes", label: "Agentes IA", icon: Bot, badge: "proposals" as const },
  { to: "/calendario", label: "Calendario", icon: CalendarDays },
  { to: "/reportes", label: "Reportes", icon: BarChart3 },
  { to: "/bitacora", label: "Bitácora", icon: ScrollText },
];

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { data: notif } = useQuery({ queryKey: ["notifications"], queryFn: () => api.get<{ count: number; items: any[] }>("/api/notifications"), refetchInterval: 30000 });
  const { data: cfg } = useQuery({ queryKey: ["config"], queryFn: () => api.get<any>("/api/config") });
  const pending = notif?.items.filter((i) => i.type === "propuesta").length ?? 0;
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center gap-2.5 px-5">
        <Logo />
        <div className="leading-tight">
          <p className="text-[15px] font-semibold tracking-tight">Clarifica</p>
          <p className="text-[11px] text-muted-foreground">De la solicitud a la ficha</p>
        </div>
      </div>
      <nav className="mt-2 flex-1 space-y-0.5 px-3">
        {NAV.map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end} onClick={onNavigate}
            className={({ isActive }) => cn("group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground", isActive && "bg-primary/10 text-primary hover:bg-primary/10 hover:text-primary")}>
            <n.icon className="size-4" />
            <span className="flex-1">{n.label}</span>
            {n.badge && pending > 0 && <span className="rounded-full bg-primary px-1.5 py-0.5 text-[10px] font-semibold text-primary-foreground">{pending}</span>}
          </NavLink>
        ))}
      </nav>
      <NavLink to="/agentes?tab=gobernanza" onClick={onNavigate} className="m-3 block rounded-xl border bg-gradient-to-br from-primary/10 to-transparent p-3.5 text-[11px] leading-relaxed text-muted-foreground transition hover:border-primary/40">
        <p className="flex items-center gap-1.5 text-xs font-semibold text-foreground"><Sparkles className="size-3.5 text-primary" /> 4 agentes · 1 aprobación humana</p>
        <p className="mt-1">Interpretan, validan, especifican y dan seguimiento. Usted decide.</p>
        {cfg?.google?.connected && <p className="mt-2 flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400"><CalendarCheck className="size-3.5" /> Google Calendar conectado</p>}
      </NavLink>
    </div>
  );
}

function GlobalSearch() {
  const [q, setQ] = useState("");
  const nav = useNavigate();
  const { data } = useQuery({ queryKey: ["search", q], queryFn: () => api.get<any>(`/api/search?q=${encodeURIComponent(q)}`), enabled: q.trim().length >= 2 });
  const open = q.trim().length >= 2;
  const go = (path: string) => { setQ(""); nav(path); };
  return (
    <Popover open={open} onOpenChange={(o) => !o && setQ("")}>
      <PopoverAnchor asChild>
        <div className="relative w-full max-w-md">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar proyectos y tareas…" className="h-9 bg-muted/50 pl-9 shadow-none" />
        </div>
      </PopoverAnchor>
      <PopoverContent align="start" className="w-[var(--radix-popover-trigger-width)] min-w-80 p-1.5">
        {!data ? <p className="p-2 text-xs text-muted-foreground">Buscando…</p> : (
          <>
            {data.projects.length === 0 && data.tasks.length === 0 && <p className="p-2 text-xs text-muted-foreground">Sin resultados para «{q}».</p>}
            {data.projects.length > 0 && <p className="px-2 pb-1 pt-1.5 text-[11px] font-medium text-muted-foreground">Proyectos</p>}
            {data.projects.map((p: any) => <button key={p.id} onClick={() => go(`/proyectos/${p.id}`)} className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent"><FolderKanban className="size-3.5 text-muted-foreground" />{p.case_id ? `${p.case_id} · ` : ""}{p.title || "(sin título)"}</button>)}
            {data.tasks.length > 0 && <p className="px-2 pb-1 pt-2 text-[11px] font-medium text-muted-foreground">Tareas</p>}
            {data.tasks.map((t: any) => <button key={t.id} onClick={() => go(`/tablero?tarea=${t.id}`)} className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent"><KanbanSquare className="size-3.5 text-muted-foreground" /><span className="truncate">{t.title}</span></button>)}
          </>
        )}
      </PopoverContent>
    </Popover>
  );
}

function Notifications() {
  const nav = useNavigate();
  const { data } = useQuery({ queryKey: ["notifications"], queryFn: () => api.get<{ count: number; items: any[] }>("/api/notifications"), refetchInterval: 30000 });
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="icon" className="relative" aria-label="Notificaciones">
          <Bell />
          {!!data?.count && <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-red-500 ring-2 ring-background" />}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-96 p-0">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <p className="text-sm font-semibold">Notificaciones</p>
          <span className="text-xs text-muted-foreground">{data?.count ?? 0}</span>
        </div>
        <div className="max-h-96 overflow-y-auto p-1.5">
          {!data?.items.length && <p className="p-4 text-center text-xs text-muted-foreground">Todo al día: sin propuestas pendientes ni tareas vencidas.</p>}
          {data?.items.map((i) => (
            <button key={i.type + i.id} onClick={() => nav(i.type === "propuesta" ? "/agentes?tab=aprobaciones" : `/tablero?tarea=${i.id}`)} className="flex w-full items-start gap-3 rounded-md px-2.5 py-2 text-left hover:bg-accent">
              <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", i.type === "propuesta" ? "bg-blue-500" : "bg-red-500")} />
              <span className="flex-1"><span className="block text-sm leading-snug">{i.title}</span><span className="text-[11px] text-muted-foreground">{i.type === "propuesta" ? "Requiere aprobación" : "Venció"} · {relative(i.at)}</span></span>
            </button>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}

export function UserDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const user = useUser();
  const [name, setName] = useState(user);
  const reserved = /^(agente|agent|sistema|llm)/i.test(name.trim());
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Perfil de usuario</DialogTitle>
          <DialogDescription>Su nombre queda registrado como autor de cada cambio en el historial y la bitácora. (No hay autenticación: ver limitaciones.)</DialogDescription>
        </DialogHeader>
        <Input autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="Nombre y apellido" />
        {reserved && <p className="text-xs text-destructive">Ese nombre está reservado para agentes.</p>}
        <DialogFooter>
          <Button disabled={!name.trim() || reserved} onClick={() => { setUser(name); onOpenChange(false); }}>Guardar</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function AppLayout() {
  const user = useUser();
  const { dark, toggle } = useTheme();
  const [mobile, setMobile] = useState(false);
  const [profile, setProfile] = useState(!user);
  const initials = user ? user.split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase() : "?";
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 border-r bg-sidebar lg:block"><Sidebar /></aside>
      {mobile && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMobile(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 border-r bg-sidebar shadow-xl">
            <button className="absolute right-3 top-4 rounded-md p-1 hover:bg-accent" onClick={() => setMobile(false)}><X className="size-4" /></button>
            <Sidebar onNavigate={() => setMobile(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b bg-background/85 px-4 backdrop-blur lg:px-8">
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setMobile(true)}><Menu /></Button>
          <GlobalSearch />
          <div className="ml-auto flex items-center gap-1">
            <Button variant="ghost" size="icon" onClick={toggle} aria-label="Cambiar tema">{dark ? <Sun /> : <Moon />}</Button>
            <Notifications />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button className="ml-1 flex items-center gap-2 rounded-lg px-1.5 py-1 hover:bg-accent">
                  <span className="grid size-8 place-items-center rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 text-xs font-semibold text-white">{initials}</span>
                  <span className="hidden text-sm font-medium sm:block">{user || "Sin usuario"}</span>
                  <ChevronDown className="hidden size-3.5 text-muted-foreground sm:block" />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuLabel>{user || "Sin usuario definido"}</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => setProfile(true)}><UserRound className="size-4" /> Cambiar nombre</DropdownMenuItem>
                <DropdownMenuItem onSelect={toggle}>{dark ? <Sun className="size-4" /> : <Moon className="size-4" />} Modo {dark ? "claro" : "oscuro"}</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 lg:px-8 lg:py-8"><Outlet /></main>
      </div>
      <UserDialog open={profile} onOpenChange={setProfile} />
    </div>
  );
}
