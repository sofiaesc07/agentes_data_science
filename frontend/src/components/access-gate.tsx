import { useEffect, useState } from "react";
import { Lock } from "lucide-react";
import { ACCESS_KEY, api, getAccess } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Logo } from "@/components/layout/app-layout";

/** Si el servidor define APP_ACCESS_CODE, pide el código antes de mostrar la app. */
export function AccessGate({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<"checking" | "open" | "locked">("checking");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const check = async () => {
    try {
      const st = await api.get<{ required: boolean }>("/api/auth/status");
      setState(!st.required || getAccess() ? "open" : "locked");
    } catch { setState("open"); }
  };
  useEffect(() => {
    check();
    const lock = () => setState("locked");
    window.addEventListener("clarifica-locked", lock);
    return () => window.removeEventListener("clarifica-locked", lock);
  }, []);
  const submit = async () => {
    setError("");
    try {
      await api.post("/api/auth/check", { code });
      localStorage.setItem(ACCESS_KEY, code);
      setState("open");
    } catch (e) { setError((e as Error).message); }
  };
  if (state === "checking") return null;
  if (state === "open") return <>{children}</>;
  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-br from-blue-50 via-background to-indigo-50 p-6 dark:from-background dark:to-background">
      <div className="w-full max-w-sm rounded-2xl border bg-card p-8 shadow-xl">
        <div className="flex items-center gap-3"><Logo className="size-10" /><div><p className="text-lg font-semibold tracking-tight">Clarifica</p><p className="text-xs text-muted-foreground">De la solicitud a la ficha técnica</p></div></div>
        <p className="mt-6 flex items-center gap-2 text-sm font-medium"><Lock className="size-4" /> Código de acceso</p>
        <Input className="mt-2" type="password" autoFocus value={code} onChange={(e) => setCode(e.target.value)} onKeyDown={(e) => e.key === "Enter" && code && submit()} />
        {error && <p className="mt-2 text-xs text-destructive">{error}</p>}
        <Button className="mt-4 w-full" disabled={!code} onClick={submit}>Entrar</Button>
      </div>
    </div>
  );
}
