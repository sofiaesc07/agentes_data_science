import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const TZ = "America/Guatemala";
export function fmtDateTime(iso?: string | null) {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("es-GT", { timeZone: TZ, day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(iso));
}
export function fmtDate(iso?: string | null) {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("es-GT", { timeZone: TZ, day: "2-digit", month: "short", year: "numeric" }).format(new Date(iso));
}
export function fmtTime(iso?: string | null) {
  if (!iso) return "";
  return new Intl.DateTimeFormat("es-GT", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(iso));
}
/** Fecha local (Guatemala) YYYY-MM-DD de un ISO UTC. */
export function localDay(iso: string) {
  const p = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date(iso));
  const g = (t: string) => p.find((x) => x.type === t)!.value;
  return `${g("year")}-${g("month")}-${g("day")}`;
}
/** Convierte fecha y hora locales de Guatemala (UTC-6, sin horario de verano) a ISO UTC. */
export function gtToUtcIso(date: string, time = "17:00") {
  return new Date(`${date}T${time}:00-06:00`).toISOString();
}
export function utcToGtInput(iso?: string | null) {
  if (!iso) return { date: "", time: "17:00" };
  const d = localDay(iso);
  return { date: d, time: fmtTime(iso) };
}
export function relative(iso?: string | null) {
  if (!iso) return "";
  const diff = (new Date(iso).getTime() - Date.now()) / 36e5;
  const rtf = new Intl.RelativeTimeFormat("es", { numeric: "auto" });
  if (Math.abs(diff) < 24) return rtf.format(Math.round(diff), "hour");
  return rtf.format(Math.round(diff / 24), "day");
}
