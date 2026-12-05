import type { Status } from "./types";

export const STATUS_LABEL: Record<Status, string> = {
  pendiente: "Pendiente", en_progreso: "En progreso", en_revision: "En revisión", bloqueada: "Bloqueada",
  completada: "Completada", cancelada: "Cancelada",
};
export const STATUS_DOT: Record<Status, string> = {
  pendiente: "bg-slate-400", en_progreso: "bg-blue-500", en_revision: "bg-violet-500", bloqueada: "bg-red-500",
  completada: "bg-emerald-500", cancelada: "bg-zinc-400",
};
export const STATUS_COLOR: Record<Status, string> = {
  pendiente: "#94a3b8", en_progreso: "#3b82f6", en_revision: "#8b5cf6", bloqueada: "#ef4444", completada: "#10b981", cancelada: "#a1a1aa",
};
export const KANBAN_COLUMNS: Status[] = ["pendiente", "en_progreso", "en_revision", "completada", "bloqueada"];
export const KIND_LABEL: Record<string, string> = { pregunta: "Pregunta", revision_ficha: "Revisión de ficha", accion: "Acción" };
export const PROJECT_STATUS: Record<string, { label: string; variant: "default" | "secondary" | "success" | "warning" | "destructive" | "muted" }> = {
  recibida: { label: "Recibida", variant: "secondary" },
  en_aclaracion: { label: "En aclaración", variant: "warning" },
  ficha_lista: { label: "Ficha lista", variant: "default" },
  aprobada: { label: "Aprobada", variant: "success" },
  cancelada: { label: "Cancelada", variant: "muted" },
};
export const AGENT_META: Record<string, { short: string; color: string; ring: string }> = {
  agente_1_interpretacion: { short: "Interpretación", color: "from-sky-500 to-blue-600", ring: "ring-sky-500/30" },
  agente_2_validacion: { short: "Validación", color: "from-amber-500 to-orange-600", ring: "ring-amber-500/30" },
  agente_3_especificacion: { short: "Especificación", color: "from-violet-500 to-purple-600", ring: "ring-violet-500/30" },
  agente_4_seguimiento: { short: "Seguimiento", color: "from-emerald-500 to-teal-600", ring: "ring-emerald-500/30" },
};
export const OUTCOME_VARIANT: Record<string, "success" | "destructive" | "warning" | "secondary" | "muted"> = {
  ok: "success", denegado: "destructive", error: "destructive", escalado: "warning", info_incompleta: "warning",
};
export const ACTION_LABEL: Record<string, string> = {
  registrar_pendientes: "Registrar pendientes con recordatorio", programar_recordatorio: "Programar recordatorio",
  reprogramar_recordatorio: "Reprogramar recordatorio", solicitar_actualizacion_estado: "Solicitar actualización de estado",
  solicitar_informacion: "Solicitar información", registrar_respuesta: "Registrar respuesta del solicitante",
};
