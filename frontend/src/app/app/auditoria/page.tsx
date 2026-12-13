"use client";

import { ChevronDown, ChevronRight, Download } from "lucide-react";
import { Fragment, useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { api, downloadFile, type AuditItem, type Page } from "@/lib/api";
import { auditLabel, entityLabel, formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";

type Member = { user_id: string; full_name: string; email: string };
const PAGE_SIZE = 50;
const RESULT: Record<string, string> = { success: "Correcto", failure: "Fallido", denied: "Denegado" };

function Values({ title, data }: { title: string; data: Record<string, unknown> | null }) {
  if (!data || !Object.keys(data).length) return null;
  return (
    <div>
      <p className="mb-1 text-xs font-medium uppercase text-slate-500">{title}</p>
      <dl className="grid grid-cols-[minmax(100px,auto)_1fr] gap-x-3 gap-y-1 text-xs">
        {Object.entries(data).map(([k, v]) => (
          <Fragment key={k}>
            <dt className="text-slate-500">{k}</dt>
            <dd className="break-all font-mono">{typeof v === "object" ? JSON.stringify(v) : String(v ?? "—")}</dd>
          </Fragment>
        ))}
      </dl>
    </div>
  );
}

export default function AuditPage() {
  const { can } = useSession();
  const [data, setData] = useState<Page<AuditItem> | null>(null);
  const [actions, setActions] = useState<string[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [action, setAction] = useState("");
  const [user, setUser] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const params = useCallback(() => {
    const p = new URLSearchParams();
    if (action) p.set("action", action);
    if (user) p.set("user_id", user);
    // Fechas locales de Colombia (UTC-5) convertidas a instantes
    if (from) p.set("date_from", `${from}T00:00:00-05:00`);
    if (to) p.set("date_to", `${to}T23:59:59-05:00`);
    if (q.trim()) p.set("q", q.trim());
    return p;
  }, [action, user, from, to, q]);

  useEffect(() => {
    api<string[]>("/audit/actions").then(setActions).catch(() => null);
    api<Member[]>("/users").then(setMembers).catch(() => null);
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      const p = params();
      p.set("page", String(page));
      p.set("page_size", String(PAGE_SIZE));
      api<Page<AuditItem>>(`/audit?${p}`).then((d) => { setData(d); setError(null); }).catch(() => setError("No pudimos cargar la auditoría."));
    }, 250);
    return () => clearTimeout(t);
  }, [params, page]);

  if (!can("audit:read")) return <Alert>No tienes permiso para consultar la auditoría.</Alert>;
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;
  const reset = (fn: (v: string) => void) => (v: string) => { fn(v); setPage(1); };

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Auditoría</h1>
          <p className="text-sm text-slate-600 dark:text-slate-300">Registro inmutable de las acciones en tu organización.</p>
        </div>
        {can("data:export") && (
          <Button variant="outline" onClick={() => downloadFile(`/audit/export.csv?${params()}`, "auditoria-vence360.csv").catch(() => setError("No pudimos exportar."))}>
            <Download className="h-4 w-4" aria-hidden /> Exportar CSV
          </Button>
        )}
      </div>
      {error && <Alert>{error}</Alert>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div><Label htmlFor="a-action">Acción</Label>
          <Select id="a-action" value={action} onChange={(e) => reset(setAction)(e.target.value)}>
            <option value="">Todas</option>
            {actions.map((a) => <option key={a} value={a}>{auditLabel(a)}</option>)}
          </Select></div>
        <div><Label htmlFor="a-user">Usuario</Label>
          <Select id="a-user" value={user} onChange={(e) => reset(setUser)(e.target.value)}>
            <option value="">Todos</option>
            {members.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name}</option>)}
          </Select></div>
        <div><Label htmlFor="a-from">Desde</Label><Input id="a-from" type="date" value={from} onChange={(e) => reset(setFrom)(e.target.value)} /></div>
        <div><Label htmlFor="a-to">Hasta</Label><Input id="a-to" type="date" value={to} onChange={(e) => reset(setTo)(e.target.value)} /></div>
        <div><Label htmlFor="a-q">Buscar en los valores</Label><Input id="a-q" value={q} onChange={(e) => reset(setQ)(e.target.value)} placeholder="Ej. nombre de una obligación" /></div>
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Eventos de auditoría</caption>
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
              <tr><th className="w-8 px-3 py-3"><span className="sr-only">Detalle</span></th><th className="px-3 py-3">Fecha</th><th className="px-3 py-3">Usuario</th><th className="px-3 py-3">Acción</th><th className="px-3 py-3">Resultado</th><th className="px-3 py-3">IP</th></tr>
            </thead>
            <tbody>
              {data?.items.length === 0 && <tr><td colSpan={6} className="px-3 py-8 text-center text-slate-500">No hay eventos con estos filtros.</td></tr>}
              {data?.items.map((e) => {
                const expanded = open === e.id;
                return (
                  <Fragment key={e.id}>
                    <tr className="border-b border-slate-100 dark:border-slate-800">
                      <td className="px-3 py-2">
                        <button onClick={() => setOpen(expanded ? null : e.id)} aria-expanded={expanded} aria-label={`Ver detalle: ${auditLabel(e.action)}`} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-navy-800">
                          {expanded ? <ChevronDown className="h-4 w-4" aria-hidden /> : <ChevronRight className="h-4 w-4" aria-hidden />}
                        </button>
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 tabular-nums">{formatDateTime(e.created_at)}</td>
                      <td className="px-3 py-2">{e.user_name ?? "Sistema"}{e.user_email && <p className="text-xs text-slate-500">{e.user_email}</p>}</td>
                      <td className="px-3 py-2">{auditLabel(e.action)}{e.entity_type && <p className="text-xs text-slate-500">{entityLabel(e.entity_type)}</p>}</td>
                      <td className="px-3 py-2"><span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", e.result === "success" ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800")}>{RESULT[e.result] ?? e.result}</span></td>
                      <td className="px-3 py-2 font-mono text-xs">{e.ip ?? "—"}</td>
                    </tr>
                    {expanded && (
                      <tr className="border-b border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-navy-800">
                        <td />
                        <td colSpan={5} className="space-y-3 px-3 py-3">
                          <div className="grid gap-4 md:grid-cols-2">
                            <Values title="Antes" data={e.before} />
                            <Values title="Después" data={e.after} />
                          </div>
                          <p className="text-xs text-slate-500">Código interno: {e.action} · Entidad: {e.entity_id ?? "—"} · Correlación: {e.correlation_id ?? "—"}</p>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
      {data && data.total > PAGE_SIZE && (
        <div className="flex items-center justify-end gap-2 text-sm">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span>Página {page} de {pages} · {data.total} eventos</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Siguiente</Button>
        </div>
      )}
    </div>
  );
}
