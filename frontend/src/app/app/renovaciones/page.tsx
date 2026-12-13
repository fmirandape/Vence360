"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { api, type Obligation, type Page, type RenewalPage } from "@/lib/api";
import { daysLabel, formatDate } from "@/lib/labels";
import { cn, copFormatter } from "@/lib/utils";

const DUE_STATUSES = ["vencido", "critico", "alerta", "proximo"];

export default function RenewalsPage() {
  const { can } = useSession();
  const [due, setDue] = useState<Page<Obligation> | null>(null);
  const [hist, setHist] = useState<RenewalPage | null>(null);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const canRenew = can("renewals:write");

  useEffect(() => {
    const qs = new URLSearchParams({ sort: "due_date", order: "asc", page_size: "50" });
    DUE_STATUSES.forEach((s) => qs.append("status", s));
    api<Page<Obligation>>(`/obligations?${qs}`).then(setDue).catch(() => setError("No pudimos cargar las obligaciones por renovar."));
  }, []);

  const loadHist = useCallback(() => {
    const qs = new URLSearchParams({ page: String(page), page_size: "20" });
    if (from) qs.set("date_from", from);
    if (to) qs.set("date_to", to);
    api<RenewalPage>(`/renewals?${qs}`).then(setHist).catch(() => setError("No pudimos cargar el historial."));
  }, [page, from, to]);
  useEffect(() => { loadHist(); }, [loadHist]);

  const pages = hist ? Math.max(1, Math.ceil(hist.total / hist.page_size)) : 1;
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Renovaciones</h1>
      {error && <Alert>{error}</Alert>}

      <Card>
        <CardHeader><CardTitle>Por renovar ({due?.total ?? "…"})</CardTitle></CardHeader>
        <CardContent>
          <p className="mb-3 text-sm text-slate-500">Obligaciones activas próximas a vencer, en alerta, críticas o vencidas, de la más urgente a la menos urgente.</p>
          {due && due.items.length === 0 ? (
            <p className="text-sm text-slate-500">No hay obligaciones pendientes de renovar.</p>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800" aria-label="Obligaciones por renovar">
              {due?.items.map((o) => (
                <li key={o.id} className="flex flex-wrap items-center gap-3 py-3 text-sm">
                  <div className="min-w-0 flex-1">
                    <Link href={`/app/obligaciones/${o.id}`} className="font-medium hover:underline">{o.name}</Link>
                    <p className="text-xs text-slate-500">{o.category.name} · vence {formatDate(o.due_date)} · {daysLabel(o.days_remaining)} · {o.owner?.full_name ?? "Sin responsable"}</p>
                  </div>
                  <StatusBadge status={o.status} />
                  {canRenew && (
                    <Link href={`/app/obligaciones/${o.id}?renovar=1`} className={cn(buttonVariants({ size: "sm", variant: "outline" }))} aria-label={`Renovar ${o.name}`}>
                      Renovar
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Historial de renovaciones</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-end gap-3">
            <div><Label htmlFor="from">Desde</Label><Input id="from" type="date" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1); }} /></div>
            <div><Label htmlFor="to">Hasta</Label><Input id="to" type="date" value={to} onChange={(e) => { setTo(e.target.value); setPage(1); }} /></div>
            {hist && (
              <p className="ml-auto text-sm">
                {hist.total} renovaci{hist.total === 1 ? "ón" : "ones"} · costo real total <strong>{copFormatter.format(Number(hist.total_cost_cop))}</strong>
              </p>
            )}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Historial de renovaciones</caption>
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Renovada el</th><th className="py-2 pr-4">Obligación</th><th className="py-2 pr-4">Vencimiento anterior → nuevo</th>
                  <th className="py-2 pr-4">Costo real</th><th className="py-2">Registró</th>
                </tr>
              </thead>
              <tbody>
                {hist?.items.length === 0 && (
                  <tr><td colSpan={5} className="py-8 text-center text-slate-500">Sin renovaciones en este periodo.</td></tr>
                )}
                {hist?.items.map((r) => (
                  <tr key={r.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                    <td className="py-2 pr-4">{formatDate(r.renewed_on)}</td>
                    <td className="py-2 pr-4">
                      <Link href={`/app/obligaciones/${r.obligation_id}`} className="font-medium hover:underline">{r.obligation_name}</Link>
                      <p className="text-xs text-slate-500">{r.category.name}{r.reference ? ` · ${r.reference}` : ""}</p>
                    </td>
                    <td className="py-2 pr-4">{formatDate(r.previous_due_date)} → <strong>{formatDate(r.new_due_date)}</strong></td>
                    <td className="py-2 pr-4">{r.actual_cost ? (r.currency === "COP" ? copFormatter.format(Number(r.actual_cost)) : `${r.actual_cost} ${r.currency}`) : "—"}</td>
                    <td className="py-2">{r.renewed_by?.full_name ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {hist && hist.total > hist.page_size && (
            <div className="flex items-center justify-end gap-2 text-sm">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
              <span>Página {page} de {pages}</span>
              <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Siguiente</Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
