"use client";

import { Mail, Phone } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Card } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { api, ApiError, type ContactPage, type ContactRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";

const STATUS: Record<ContactRequest["status"], string> = {
  nuevo: "Nueva",
  contactado: "Contactada",
  descartado: "Descartada",
};
const STATUS_CLS: Record<ContactRequest["status"], string> = {
  nuevo: "bg-blue-50 text-electric-600 ring-blue-200",
  contactado: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  descartado: "bg-slate-100 text-slate-600 ring-slate-200",
};
const SIZE: Record<string, string> = { "1-10": "1 a 10", "11-50": "11 a 50", "51-200": "51 a 200", "201+": "Más de 200" };

export default function ContactRequestsPage() {
  const { me } = useSession();
  const [data, setData] = useState<ContactPage | null>(null);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await api<ContactPage>(`/admin/contact-requests${filter ? `?status=${filter}` : ""}`));
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No pudimos cargar las solicitudes.");
    }
  }, [filter]);

  useEffect(() => {
    if (me.is_superadmin) load();
  }, [load, me.is_superadmin]);

  async function setStatus(id: string, status: ContactRequest["status"]) {
    try {
      await api(`/admin/contact-requests/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo actualizar la solicitud.");
    }
  }

  if (!me.is_superadmin) {
    return <Alert>Esta sección es solo para la administración de la plataforma.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Solicitudes de demostración y contacto</h1>
          <p className="mt-1 text-sm text-slate-500">
            Llegan desde el formulario de la página principal. {data ? `${data.new_count} sin atender.` : ""}
          </p>
        </div>
        <div className="w-48">
          <Label htmlFor="f-status">Estado</Label>
          <Select id="f-status" value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
      </div>
      {error && <Alert>{error}</Alert>}
      {data && data.items.length === 0 && (
        <Card className="p-8 text-center text-sm text-slate-500">No hay solicitudes {filter ? "con este estado" : "todavía"}.</Card>
      )}
      <ul className="space-y-3">
        {data?.items.map((r) => (
          <li key={r.id}>
            <Card className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold">
                    {r.company} <span className="font-normal text-slate-500">· {r.name}</span>
                  </p>
                  <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600 dark:text-slate-300">
                    <a href={`mailto:${r.email}`} className="inline-flex items-center gap-1 hover:underline"><Mail className="h-3.5 w-3.5" aria-hidden />{r.email}</a>
                    {r.phone && <span className="inline-flex items-center gap-1"><Phone className="h-3.5 w-3.5" aria-hidden />{r.phone}</span>}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {r.kind === "demo" ? "Demostración" : "Contacto"} · {formatDateTime(r.created_at)}
                    {r.sector ? ` · ${r.sector}` : ""}
                    {r.company_size ? ` · ${SIZE[r.company_size] ?? r.company_size} personas` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-medium ring-1", STATUS_CLS[r.status])}>{STATUS[r.status]}</span>
                  <Select
                    aria-label={`Cambiar estado de la solicitud de ${r.company}`}
                    value={r.status}
                    onChange={(e) => setStatus(r.id, e.target.value as ContactRequest["status"])}
                    className="h-8 w-36 text-xs"
                  >
                    {Object.entries(STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </Select>
                </div>
              </div>
              {r.message && <p className="mt-3 whitespace-pre-line rounded-lg bg-slate-50 p-3 text-sm dark:bg-navy-800">{r.message}</p>}
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}
