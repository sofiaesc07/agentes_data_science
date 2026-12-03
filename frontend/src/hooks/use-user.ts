import { useSyncExternalStore } from "react";
import { USER_KEY, getUser } from "@/lib/api";

const listeners = new Set<() => void>();
export function setUser(name: string) {
  localStorage.setItem(USER_KEY, name.trim());
  listeners.forEach((l) => l());
}
export function useUser() {
  return useSyncExternalStore((cb) => { listeners.add(cb); return () => listeners.delete(cb); }, getUser);
}
