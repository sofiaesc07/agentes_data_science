export type Status = "pendiente" | "en_progreso" | "en_revision" | "bloqueada" | "completada" | "cancelada";

export interface Task {
  id: string; title: string; description: string; owner: string | null; priority: string; status: Status;
  due_at_utc: string | null; created_at_utc: string; updated_at_utc: string; completed_at_utc: string | null;
  last_checked_at_utc: string | null; source: string; revision: number; request_id: string | null;
  kind: "pregunta" | "revision_ficha" | "accion"; field_key: string | null; answer: string | null;
  overdue: boolean; allowed_transitions: Status[]; project?: string | null;
}
export interface HistoryEntry { from: Status | null; to: Status; by: string; at: string; source: string; reason: string; correlation_id: string }
export interface CalEvent { id: string; task_id: string | null; request_id: string | null; title: string; description: string; start_utc: string; end_utc: string; kind: string; status: string; created_by: string; sequence: number; task_status?: string | null; google_sync_status?: string | null; google_last_error?: string | null }
export interface Proposal { id: string; task_id: string | null; agent: string; action_type: string; payload: any; rationale: string; status: string; requested_at: string; decided_by: string | null; decided_at: string | null; decision_note: string | null; correlation_id: string }
export interface TaskDetail extends Task { history: HistoryEntry[]; comments: { id: string; author: string; body: string; at: string }[]; events: CalEvent[]; proposals: Proposal[]; google: { sync_status: string; last_error: string | null; event_id: string | null } | null }
export interface SpecField { clave: string; etiqueta: string; obligatorio: boolean; valor: string | string[] | null; estado: "confirmado" | "extraido" | "pendiente" | "por_aclarar"; evidencia: string; nota: string }
export interface SpecVersion { id: string; version: number; coverage_pct: number; approved: boolean; created_at_utc: string; spec: { campos: SpecField[]; cobertura_pct: number; pendientes: string[]; plantilla: string }; missing: string[]; issues: { campo: string; tipo: string; severidad: string; mensaje: string }[]; correlation_id: string }
export interface Project {
  id: string; case_id: string | null; title: string; requester: string; channel: string; status: string;
  received_at_utc: string; created_at_utc: string; created_by: string; approved_at_utc: string | null; approved_by: string | null;
  approved_with_pending: boolean; is_evaluation: boolean; is_demo: boolean; revision: number; coverage_pct: number | null;
  spec_version: number | null; tasks_total?: number; tasks_open?: number; tasks_overdue?: number; rounds_count?: number;
}
export interface ProjectDetail extends Project { raw_text: string; confirmed: Record<string, any>; specs: SpecVersion[]; tasks: Task[]; rounds: { id: string; number: number; task_ids: string[]; message_text: string; sent_by: string; sent_at_utc: string }[]; proposals: Proposal[]; events: CalEvent[] }
export interface AgentResult { agent: string; action: string; outcome: "ok" | "denegado" | "error" | "escalado" | "info_incompleta"; message: string; correlation_id: string; data: any; proposal_ids: string[]; missing_information: string[] }
export interface Run { id: string; correlation_id: string; agent: string; action: string; input: string; output: string; tools: string[]; started_at: string; finished_at: string | null; duration_ms: number | null; outcome: string; error: string | null }
