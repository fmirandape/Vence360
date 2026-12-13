"use client";

import { Archive, Ban, Copy, Pencil, RefreshCcw, RotateCcw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { ObligationForm } from "@/components/obligations/obligation-form";
import { RenewPanel } from "@/components/obligations/renew-panel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge, STATUS_STYLES } from "@/components/ui/status-badge";
import { api, ApiError, type Obligation, type PersonRef, type Renewal } from "@/lib/api";
import { CRITICALITY, daysLabel, formatDate, LIFECYCLE, PERIODICITY } from "@/lib/labels";
import { copFormatter } from "@/lib/utils";

type History = { id: string; from_status: string | null; to_status: string; from_lifecycle: string | null; to_lifecycle: string; reason: string | null; changed_at: string };
type Comment = { id: string; body: string; author: PersonRef | null; created_at: string };

const statusLabel = (s: string | null) => (s ? STATUS_STYLES[s as keyof typeof STATUS_STYLES]?.label ?? s : "—");
const dateTime = (iso: string) => new Date(iso).toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" });

export default function ObligationDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { can } = useSession();
  const [o, setO] = useState<Obligation | null>(null);
  const [history, setHistory] = useState<History[]>([]);
  const [comments, setComments] = useState<Comment[]>([]);
  const [editing, setEditing] = useState(false);
  const search = useSearchParams();
  const [renewing, setRenewing] = useState(search.get("renovar") === "1");
  const [renewals, setRenewals] = useState<Renewal[]>([]);
  const [msg, setMsg] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const [notFound, setNotFound] = useState(false);
  const canWrite = can("obligations:write");

  const load = useCallback(async () => {
    try {
      const [ob, h, c, r] = await Promise.all([
        api<Obligation>(`/obligations/${id}`),
        api<History[]>(`/obligations/${id}/history`),
        api<Comment[]>(`/obligations/${id}/comments`),
        api<Renewal[]>(`/obligations/${id}/renewals`),
      ]);
      setO(ob); setHistory(h); setComments(c); setRenewals(r);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setNotFound(true);
      else setMsg({ kind: "error", text: "No pudimos cargar la obligación." });
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  async function action(path: string, confirmText?: string, body?: object) {
    if (confirmText && !window.confirm(confirmText)) return;
    setMsg(null);
    try {
      const r = await api<Obligation>(`/obligations/${id}/${path}`, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      if (path === "duplicate") { router.push(`/app/obligaciones/${r.id}`); return; }
      await load();
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos completar la acción." });
    }
  }

  async function remove() {
    if (!window.confirm("¿Eliminar esta obligación? Quedará registrada en la auditoría, pero dejará de mostrarse.")) return;
    try {
      await api(`/obligations/${id}`, { method: "DELETE" });
      router.push("/app/obligaciones");
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos eliminar." });
    }
  }

  async function addComment(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const body = String(new FormData(form).get("body") ?? "").trim();
    if (!body) return;
    try {
      await api(`/obligations/${id}/comments`, { method: "POST", body: JSON.stringify({ body }) });
      form.reset();
      setComments(await api<Comment[]>(`/obligations/${id}/comments`));
    } catch {
      setMsg({ kind: "error", text: "No pudimos guardar el comentario." });
    }
  }

  if (notFound) return <p className="text-sm">No encontramos esta obligación. <Link href="/app/obligaciones" className="text-electric-600 underline">Volver</Link></p>;
  if (!o) return <p className="text-sm text-slate-500" aria-live="polite">Cargando…</p>;

  const active = o.lifecycle === "activa";
  const rows: [string, React.ReactNode][] = [
    ["Categoría", `${o.category.name}${o.subcategory ? ` / ${o.subcategory}` : ""}`],
    ["Vencimiento", `${formatDate(o.due_date)}${active ? ` · ${daysLabel(o.days_remaining)}` : ""}`],
    ["Inicio", formatDate(o.start_date)],
    ["Renovación", formatDate(o.renewal_date)],
    ["Periodicidad", PERIODICITY[o.periodicity as keyof typeof PERIODICITY] + (o.periodicity === "personalizada" ? ` (cada ${o.custom_interval_days} días)` : "")],
    ["Criticidad", CRITICALITY[o.criticality as keyof typeof CRITICALITY]],
    ["Responsable", o.owner?.full_name ?? "Sin asignar"],
    ["Suplente", o.backup_owner?.full_name ?? "—"],
    ["Sede", o.location?.name ?? "—"],
    ["Área", o.department?.name ?? "—"],
    ["Proveedor", o.provider ?? "—"],
    ["Valor estimado", o.estimated_value ? (o.currency === "COP" ? copFormatter.format(Number(o.estimated_value)) : `${o.estimated_value} ${o.currency}`) : "—"],
    ["Etiquetas", o.tags.length ? o.tags.join(", ") : "—"],
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <Link href="/app/obligaciones" className="text-sm text-electric-600 hover:underline">← Obligaciones</Link>
        <div className="mt-2 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">{o.name}</h1>
            <div className="mt-2 flex items-center gap-2 text-sm text-slate-500">
              <StatusBadge status={o.status} />
              {!active && <span>{LIFECYCLE[o.lifecycle]}</span>}
              {o.code && <span>· {o.code}</span>}
            </div>
          </div>
          {(canWrite || can("renewals:write")) && (
            <div className="flex flex-wrap gap-2">
              {active && can("renewals:write") && <Button size="sm" onClick={() => { setRenewing(!renewing); setEditing(false); }}><RefreshCcw className="h-4 w-4" aria-hidden />Renovar</Button>}
              {active && <Button size="sm" variant="outline" onClick={() => setEditing(!editing)}><Pencil className="h-4 w-4" aria-hidden />{editing ? "Cerrar edición" : "Editar"}</Button>}
              <Button size="sm" variant="outline" onClick={() => action("duplicate")}><Copy className="h-4 w-4" aria-hidden />Duplicar</Button>
              {active && <Button size="sm" variant="outline" onClick={() => action("archive", "¿Archivar esta obligación? Dejará de generar alertas.")}><Archive className="h-4 w-4" aria-hidden />Archivar</Button>}
              {active && <Button size="sm" variant="outline" onClick={() => { const reason = window.prompt("Motivo de la cancelación (opcional)"); if (reason !== null) action("cancel", undefined, { reason: reason || null }); }}><Ban className="h-4 w-4" aria-hidden />Cancelar</Button>}
              {!active && <Button size="sm" variant="outline" onClick={() => action("restore")}><RotateCcw className="h-4 w-4" aria-hidden />Restaurar</Button>}
              {can("obligations:delete") && <Button size="sm" variant="ghost" className="text-red-600" onClick={remove}><Trash2 className="h-4 w-4" aria-hidden />Eliminar</Button>}
            </div>
          )}
        </div>
      </div>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}

      {renewing && active && can("renewals:write") && (
        <Card>
          <CardHeader><CardTitle>Registrar renovación</CardTitle></CardHeader>
          <CardContent>
            <RenewPanel
              obligation={o}
              onCancel={() => setRenewing(false)}
              onDone={() => { setRenewing(false); setMsg({ kind: "success", text: "Renovación registrada. El estado y las alertas se recalcularon con la nueva fecha." }); load(); }}
            />
          </CardContent>
        </Card>
      )}

      {editing ? (
        <Card><CardContent className="pt-6">
          <ObligationForm initial={o} submitLabel="Guardar cambios" onSaved={(saved) => { setO(saved); setEditing(false); load(); }} />
        </CardContent></Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader><CardTitle>Detalle</CardTitle></CardHeader>
            <CardContent>
              <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
                {rows.map(([k, v]) => (<div key={k}><dt className="text-slate-500">{k}</dt><dd className="font-medium">{v}</dd></div>))}
              </dl>
              {o.description && <div className="mt-5 text-sm"><p className="text-slate-500">Descripción</p><p className="whitespace-pre-line">{o.description}</p></div>}
              {o.consequences && <div className="mt-4 text-sm"><p className="text-slate-500">Consecuencias del incumplimiento</p><p className="whitespace-pre-line">{o.consequences}</p></div>}
              {o.notes && <div className="mt-4 text-sm"><p className="text-slate-500">Observaciones</p><p className="whitespace-pre-line">{o.notes}</p></div>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Historial</CardTitle></CardHeader>
            <CardContent>
              <ol className="space-y-3 text-sm">
                {history.map((h) => (
                  <li key={h.id} className="border-l-2 border-slate-200 pl-3 dark:border-slate-700">
                    <p className="font-medium">{h.from_status ? `${statusLabel(h.from_status)} → ${statusLabel(h.to_status)}` : `Creada como ${statusLabel(h.to_status)}`}</p>
                    {h.from_lifecycle && h.from_lifecycle !== h.to_lifecycle && <p>{LIFECYCLE[h.from_lifecycle as keyof typeof LIFECYCLE]} → {LIFECYCLE[h.to_lifecycle as keyof typeof LIFECYCLE]}</p>}
                    {h.reason && <p className="text-slate-500">{h.reason}</p>}
                    <p className="text-xs text-slate-400">{dateTime(h.changed_at)}</p>
                  </li>
                ))}
              </ol>
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader><CardTitle>Renovaciones</CardTitle></CardHeader>
        <CardContent>
          {renewals.length === 0 ? (
            <p className="text-sm text-slate-500">Aún no hay renovaciones registradas.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Renovaciones de esta obligación</caption>
                <thead className="text-xs uppercase text-slate-500">
                  <tr><th className="py-2 pr-4">Renovada el</th><th className="py-2 pr-4">Vencimiento anterior → nuevo</th><th className="py-2 pr-4">Costo real</th><th className="py-2 pr-4">Referencia</th><th className="py-2">Registró</th></tr>
                </thead>
                <tbody>
                  {renewals.map((r) => (
                    <tr key={r.id} className="border-t border-slate-100 dark:border-slate-800">
                      <td className="py-2 pr-4">{formatDate(r.renewed_on)}</td>
                      <td className="py-2 pr-4">{formatDate(r.previous_due_date)} → <strong>{formatDate(r.new_due_date)}</strong></td>
                      <td className="py-2 pr-4">{r.actual_cost ? (r.currency === "COP" ? copFormatter.format(Number(r.actual_cost)) : `${r.actual_cost} ${r.currency}`) : "—"}</td>
                      <td className="py-2 pr-4">{r.reference ?? "—"}{r.notes && <p className="text-xs text-slate-500">{r.notes}</p>}</td>
                      <td className="py-2">{r.renewed_by?.full_name ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Comentarios</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          {comments.length === 0 && <p className="text-sm text-slate-500">Todavía no hay comentarios.</p>}
          <ul className="space-y-3">
            {comments.map((c) => (
              <li key={c.id} className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-navy-800">
                <p className="whitespace-pre-line">{c.body}</p>
                <p className="mt-1 text-xs text-slate-500">{c.author?.full_name ?? "Usuario eliminado"} · {dateTime(c.created_at)}</p>
              </li>
            ))}
          </ul>
          {canWrite && (
            <form onSubmit={addComment} className="flex gap-2">
              <label htmlFor="body" className="sr-only">Nuevo comentario</label>
              <input id="body" name="body" maxLength={4000} placeholder="Escribe un comentario" className="h-10 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-sm dark:border-slate-700 dark:bg-navy-900" />
              <Button type="submit">Comentar</Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
