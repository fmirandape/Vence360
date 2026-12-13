"use client";

import { useEffect, useState } from "react";

import { CatalogManager } from "@/components/app/catalog-manager";
import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";

type Settings = {
  threshold_upcoming_days: number;
  threshold_alert_days: number;
  threshold_critical_days: number;
  alert_offsets: number[];
  overdue_reminder_every_days: number;
  send_window_start: string;
  send_window_end: string;
};

export default function SettingsPage() {
  const { can } = useSession();
  const [s, setS] = useState<Settings | null>(null);
  const [msg, setMsg] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const editable = can("alerts:configure");

  useEffect(() => { api<Settings>("/tenants/current/settings").then(setS).catch(() => null); }, []);

  async function save(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setMsg(null);
    try {
      const body = {
        threshold_upcoming_days: Number(f.get("up")),
        threshold_alert_days: Number(f.get("al")),
        threshold_critical_days: Number(f.get("cr")),
        alert_offsets: String(f.get("offsets")).split(",").map((x) => Number(x.trim())).filter((x) => !Number.isNaN(x)),
        send_window_start: f.get("ws"),
        send_window_end: f.get("we"),
      };
      setS(await api<Settings>("/tenants/current/settings", { method: "PATCH", body: JSON.stringify(body) }));
      setMsg({ kind: "success", text: "Configuración guardada." });
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos guardar." });
    }
  }

  if (!s) return <p className="text-sm text-slate-500">Cargando…</p>;
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Configuración</h1>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
      <Card>
        <CardHeader><CardTitle>Umbrales del semáforo</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={save} className="space-y-5">
            <fieldset disabled={!editable} className="grid gap-4 sm:grid-cols-3">
              <div><Label htmlFor="up">Próximo a vencer (días)</Label><Input id="up" name="up" type="number" min={1} defaultValue={s.threshold_upcoming_days} /></div>
              <div><Label htmlFor="al">En alerta (días)</Label><Input id="al" name="al" type="number" min={1} defaultValue={s.threshold_alert_days} /></div>
              <div><Label htmlFor="cr">Crítico (días)</Label><Input id="cr" name="cr" type="number" min={0} defaultValue={s.threshold_critical_days} /></div>
              <div className="sm:col-span-3">
                <Label htmlFor="offsets">Enviar alertas estos días antes del vencimiento</Label>
                <Input id="offsets" name="offsets" defaultValue={s.alert_offsets.join(", ")} />
                <p className="mt-1 text-xs text-slate-500">Separados por coma. 0 es el día del vencimiento.</p>
              </div>
              <div><Label htmlFor="ws">Enviar desde</Label><Input id="ws" name="ws" type="time" defaultValue={s.send_window_start.slice(0, 5)} /></div>
              <div><Label htmlFor="we">Hasta</Label><Input id="we" name="we" type="time" defaultValue={s.send_window_end.slice(0, 5)} /></div>
            </fieldset>
            {editable ? <Button type="submit">Guardar</Button> : <p className="text-sm text-slate-500">Solo un administrador puede cambiar esta configuración.</p>}
          </form>
        </CardContent>
      </Card>
      <h2 className="pt-4 text-xl font-semibold text-navy-900 dark:text-white">Catálogos</h2>
      <CatalogManager kind="locations" title="Sedes" singular="sede" editable={can("catalog:manage")} />
      <CatalogManager kind="departments" title="Áreas" singular="área" editable={can("catalog:manage")} />
      <CatalogManager kind="categories" title="Categorías" singular="categoría" editable={can("catalog:manage")} />
    </div>
  );
}
