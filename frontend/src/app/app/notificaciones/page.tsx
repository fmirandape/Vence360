"use client";

import { AlertTriangle, BellRing, CheckCheck, Mail, MonitorSmartphone, Play } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { StatusBadge, type Status } from "@/components/ui/status-badge";
import {
  api,
  ApiError,
  notifyUnreadChanged,
  type Delivery,
  type EngineStatus,
  type Inbox,
  type NotificationPrefs,
  type Page,
} from "@/lib/api";
import { daysLabel, formatDate, formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";

type Tab = "bandeja" | "preferencias" | "envios";

const KIND_LABEL: Record<string, string> = {
  anticipada: "Aviso anticipado",
  vencimiento: "Día de vencimiento",
  vencida: "Recordatorio de vencida",
};
const DELIVERY_STATUS: Record<Delivery["status"], { label: string; cls: string }> = {
  pending: { label: "Pendiente", cls: "bg-slate-100 text-slate-700" },
  sent: { label: "Enviada", cls: "bg-emerald-100 text-emerald-800" },
  failed: { label: "Fallida", cls: "bg-red-100 text-red-800" },
  skipped: { label: "Omitida", cls: "bg-yellow-100 text-yellow-800" },
};

/** Hito que disparó el aviso (no los días restantes actuales). */
function milestoneLabel(offset: number) {
  if (offset === 0) return "Hito: día del vencimiento";
  return offset > 0 ? `Hito: ${offset} días antes` : `Hito: ${-offset} días después`;
}

export default function NotificationsPage() {
  const { can } = useSession();
  const isAdmin = can("alerts:configure");
  const [tab, setTab] = useState<Tab>("bandeja");
  const tabs: [Tab, string][] = [
    ["bandeja", "Bandeja"],
    ["preferencias", "Preferencias"],
    ...(isAdmin ? ([["envios", "Historial de envíos"]] as [Tab, string][]) : []),
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Notificaciones</h1>
      <div role="tablist" aria-label="Secciones de notificaciones" className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={cn(
              "-mb-px border-b-2 px-4 py-2 text-sm",
              tab === id
                ? "border-electric-600 font-medium text-navy-900 dark:text-white"
                : "border-transparent text-slate-500 hover:text-slate-800",
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === "bandeja" && <InboxTab />}
      {tab === "preferencias" && <PreferencesTab />}
      {tab === "envios" && isAdmin && <DeliveriesTab />}
    </div>
  );
}

function InboxTab() {
  const [data, setData] = useState<Inbox | null>(null);
  const [onlyUnread, setOnlyUnread] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Inbox>(`/notifications${onlyUnread ? "?unread_only=true" : ""}`)
        .then((d) => {
          setData(d);
          notifyUnreadChanged(d.unread);
        })
        .catch(() => setError("No pudimos cargar tus notificaciones.")),
    [onlyUnread],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function markRead(id: string) {
    const r = await api<{ unread: number }>(`/notifications/${id}/read`, { method: "POST" });
    notifyUnreadChanged(r.unread);
    await load();
  }
  async function markAll() {
    await api("/notifications/read-all", { method: "POST" });
    notifyUnreadChanged(0);
    await load();
  }

  if (error) return <Alert>{error}</Alert>;
  if (!data) return <p className="text-sm text-slate-500">Cargando…</p>;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
          <input type="checkbox" checked={onlyUnread} onChange={(e) => setOnlyUnread(e.target.checked)} />
          Solo sin leer
        </label>
        <Button variant="outline" size="sm" onClick={markAll} disabled={!data.unread}>
          <CheckCheck className="mr-1.5 h-4 w-4" aria-hidden /> Marcar todas como leídas
        </Button>
      </div>
      {data.items.length === 0 ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-slate-500">
            <BellRing className="mx-auto mb-2 h-6 w-6" aria-hidden />
            No tienes notificaciones{onlyUnread ? " sin leer" : ""}. Te avisaremos aquí y por correo cuando una obligación se acerque a su vencimiento.
          </CardContent>
        </Card>
      ) : (
        <ul className="space-y-2" aria-label="Notificaciones">
          {data.items.map((n) => (
            <li key={n.id}>
              <Card className={cn(!n.read_at && "border-l-4 border-l-electric-600")}>
                <CardContent className="flex flex-wrap items-center gap-3 py-4">
                  <div className="min-w-0 flex-1">
                    <p className="text-xs text-slate-500">
                      {KIND_LABEL[n.kind]} · {formatDateTime(n.created_at)}
                      {n.escalated && (
                        <span className="ml-2 inline-flex items-center gap-1 font-medium text-orange-700">
                          <AlertTriangle className="h-3 w-3" aria-hidden /> Escalamiento (eres suplente)
                        </span>
                      )}
                    </p>
                    <Link
                      href={`/app/obligaciones/${n.obligation_id}`}
                      onClick={() => !n.read_at && markRead(n.id)}
                      className="font-medium text-navy-900 hover:underline dark:text-white"
                    >
                      {n.obligation_name}
                    </Link>
                    <p className="text-sm text-slate-600 dark:text-slate-300">
                      Vence el {formatDate(n.due_date)}
                      {n.days_remaining !== null && ` · ${daysLabel(n.days_remaining)} (al generar el aviso)`}
                    </p>
                  </div>
                  {n.status && n.status in { vigente: 1, proximo: 1, alerta: 1, critico: 1, vencido: 1, inactivo: 1 } && (
                    <StatusBadge status={n.status as Status} />
                  )}
                  {!n.read_at ? (
                    <Button variant="ghost" size="sm" onClick={() => markRead(n.id)}>
                      Marcar como leída
                    </Button>
                  ) : (
                    <span className="text-xs text-slate-400">Leída</span>
                  )}
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function PreferencesTab() {
  const [prefs, setPrefs] = useState<NotificationPrefs | null>(null);
  const [msg, setMsg] = useState<{ kind: "error" | "success"; text: string } | null>(null);

  useEffect(() => {
    api<NotificationPrefs>("/notifications/preferences").then(setPrefs);
  }, []);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!prefs) return;
    setMsg(null);
    try {
      setPrefs(await api<NotificationPrefs>("/notifications/preferences", { method: "PUT", body: JSON.stringify(prefs) }));
      setMsg({ kind: "success", text: "Preferencias guardadas." });
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos guardar tus preferencias." });
    }
  }

  if (!prefs) return <p className="text-sm text-slate-500">Cargando…</p>;
  return (
    <Card>
      <CardHeader>
        <CardTitle>¿Cómo quieres recibir los avisos?</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={save} className="space-y-4">
          {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              className="mt-1"
              checked={prefs.email_enabled}
              onChange={(e) => setPrefs({ ...prefs, email_enabled: e.target.checked })}
            />
            <span>
              <span className="flex items-center gap-1.5 font-medium"><Mail className="h-4 w-4" aria-hidden /> Correo electrónico</span>
              <span className="text-sm text-slate-500">Se envía dentro del horario configurado por tu organización.</span>
            </span>
          </label>
          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              className="mt-1"
              checked={prefs.in_app_enabled}
              onChange={(e) => setPrefs({ ...prefs, in_app_enabled: e.target.checked })}
            />
            <span>
              <span className="flex items-center gap-1.5 font-medium"><MonitorSmartphone className="h-4 w-4" aria-hidden /> Dentro de Vence360</span>
              <span className="text-sm text-slate-500">Aparece en la campana y en esta bandeja.</span>
            </span>
          </label>
          <p className="text-xs text-slate-500">
            Los días de aviso y el horario de envío los define el administrador en Configuración.
          </p>
          <Button type="submit">Guardar preferencias</Button>
        </form>
      </CardContent>
    </Card>
  );
}

function DeliveriesTab() {
  const [engine, setEngine] = useState<EngineStatus | null>(null);
  const [rows, setRows] = useState<Page<Delivery> | null>(null);
  const [status, setStatus] = useState("");
  const [channel, setChannel] = useState("");
  const [page, setPage] = useState(1);
  const [msg, setMsg] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const [running, setRunning] = useState(false);

  const load = useCallback(async () => {
    const qs = new URLSearchParams({ page: String(page), page_size: "25" });
    if (status) qs.set("status", status);
    if (channel) qs.set("channel", channel);
    const [e, d] = await Promise.all([
      api<EngineStatus>("/notifications/engine"),
      api<Page<Delivery>>(`/notifications/deliveries?${qs}`),
    ]);
    setEngine(e);
    setRows(d);
  }, [page, status, channel]);
  useEffect(() => {
    load().catch(() => setMsg({ kind: "error", text: "No pudimos cargar el historial." }));
  }, [load]);

  async function runNow() {
    setRunning(true);
    setMsg(null);
    try {
      const r = await api<{ status_changes: number; queued: number }>("/notifications/engine/run", { method: "POST" });
      setMsg({
        kind: "success",
        text: `Revisión completada: ${r.status_changes} cambios de estado y ${r.queued} avisos nuevos. Los correos salen en el próximo minuto dentro del horario permitido.`,
      });
      await load();
      const u = await api<{ unread: number }>("/notifications/unread-count");
      notifyUnreadChanged(u.unread);
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos ejecutar la revisión." });
    } finally {
      setRunning(false);
    }
  }

  const pages = rows ? Math.max(1, Math.ceil(rows.total / rows.page_size)) : 1;
  return (
    <div className="space-y-4">
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-6 py-4 text-sm">
          <div>
            <p className="text-xs text-slate-500">Última revisión automática</p>
            <p className="font-medium">{engine?.last_run_at ? formatDateTime(engine.last_run_at) : "Aún no se ha ejecutado"}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Correos pendientes</p>
            <p className="font-medium">{engine?.pending_emails ?? "—"}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Correos fallidos</p>
            <p className={cn("font-medium", engine?.failed_emails ? "text-red-700" : "")}>{engine?.failed_emails ?? "—"}</p>
          </div>
          <Button className="ml-auto" variant="outline" size="sm" onClick={runNow} disabled={running}>
            <Play className="mr-1.5 h-4 w-4" aria-hidden /> {running ? "Revisando…" : "Revisar vencimientos ahora"}
          </Button>
        </CardContent>
      </Card>

      <div className="flex flex-wrap gap-3">
        <div>
          <Label htmlFor="f-status">Estado</Label>
          <Select id="f-status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">Todos</option>
            {Object.entries(DELIVERY_STATUS).map(([v, s]) => <option key={v} value={v}>{s.label}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="f-channel">Canal</Label>
          <Select id="f-channel" value={channel} onChange={(e) => { setChannel(e.target.value); setPage(1); }}>
            <option value="">Todos</option>
            <option value="email">Correo</option>
            <option value="in_app">Dentro de la app</option>
          </Select>
        </div>
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Historial de envíos de notificaciones</caption>
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="px-4 py-3">Obligación</th>
                <th className="px-4 py-3">Destinatario</th>
                <th className="px-4 py-3">Canal</th>
                <th className="px-4 py-3">Aviso</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3">Fecha</th>
              </tr>
            </thead>
            <tbody>
              {rows?.items.length === 0 && (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Sin envíos registrados.</td></tr>
              )}
              {rows?.items.map((d) => (
                <tr key={d.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                  <td className="px-4 py-3">
                    <Link href={`/app/obligaciones/${d.obligation_id}`} className="font-medium hover:underline">{d.obligation_name}</Link>
                    <p className="text-xs text-slate-500">Vence {formatDate(d.due_date)}</p>
                  </td>
                  <td className="px-4 py-3">
                    {d.recipient_name}
                    {d.escalated && <span className="ml-1 text-xs text-orange-700">(suplente)</span>}
                    <p className="text-xs text-slate-500">{d.recipient_email}</p>
                  </td>
                  <td className="px-4 py-3">{d.channel === "email" ? "Correo" : "App"}</td>
                  <td className="px-4 py-3">{KIND_LABEL[d.kind] ?? d.kind}<p className="text-xs text-slate-500">{milestoneLabel(d.offset_days)}</p></td>
                  <td className="px-4 py-3">
                    <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", DELIVERY_STATUS[d.status].cls)}>
                      {DELIVERY_STATUS[d.status].label}
                    </span>
                    {d.attempts > 1 && <p className="text-xs text-slate-500">{d.attempts} intentos</p>}
                    {d.last_error && d.status !== "sent" && <p className="text-xs text-red-700">{d.last_error}</p>}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {d.sent_at ? `Enviada ${formatDateTime(d.sent_at)}` : `Programada ${formatDateTime(d.scheduled_for)}`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {rows && rows.total > rows.page_size && (
        <div className="flex items-center justify-end gap-2 text-sm">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span>Página {page} de {pages}</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Siguiente</Button>
        </div>
      )}
    </div>
  );
}
