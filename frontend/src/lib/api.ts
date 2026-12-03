export const USER_KEY = "dsaw-user";
export const ACCESS_KEY = "clarifica-access";

export function getAccess(): string {
  try { return localStorage.getItem(ACCESS_KEY) || ""; } catch { return ""; }
}
/** Agrega el código de acceso a enlaces de descarga directa (.ics, .csv, .md). */
export function withAccess(url: string): string {
  const a = getAccess();
  return a ? `${url}${url.includes("?") ? "&" : "?"}access=${encodeURIComponent(a)}` : url;
}

export function getUser(): string {
  try { return localStorage.getItem(USER_KEY) || ""; } catch { return ""; }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

async function request<T>(method: string, url: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const u = getUser();
  if (u) headers["X-User"] = encodeURIComponent(u); // el backend lo decodifica (permite acentos)
  const a = getAccess();
  if (a) headers["X-Access-Code"] = a;
  let res: Response;
  try {
    res = await fetch(url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "No hay conexión con el backend. ¿Está corriendo uvicorn en el puerto 8000?");
  }
  if (res.status === 401 && url !== "/api/auth/check") {
    try { localStorage.removeItem(ACCESS_KEY); } catch { /* */ }
    window.dispatchEvent(new Event("clarifica-locked"));
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* */ }
    throw new ApiError(res.status, msg);
  }
  const ct = res.headers.get("content-type") || "";
  return (ct.includes("application/json") ? res.json() : res.text()) as Promise<T>;
}

export const api = {
  get: <T>(url: string) => request<T>("GET", url),
  post: <T>(url: string, body: unknown = {}) => request<T>("POST", url, body),
  patch: <T>(url: string, body: unknown) => request<T>("PATCH", url, body),
};
