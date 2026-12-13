"use client";

import { Download, Plus, Search, Upload } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { StatusBadge, STATUS_STYLES } from "@/components/ui/status-badge";
import { api, ApiError, downloadFile, type CatalogItem, type Obligation, type Page } from "@/lib/api";
import { daysLabel, formatDate } from "@/lib/labels";

const PAGE_SIZE = 25;

export default function ObligationsPage() {
  const { can } = useSession();
  const [data, setData] = useState<Page<Obligation> | null>(null);
  const [categories, setCategories] = useState<CatalogItem[]>([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [lifecycle, setLifecycle] = useState("activa");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [msg, setMsg] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const canWrite = can("obligations:write");

  const params = useCallback(() => {
    const p = new URLSearchParams({ lifecycle });
    if (q.trim()) p.set("q", q.trim());
    if (status) p.set("status", status);
    if (category) p.set("category_id", category);
    return p;
  }, [q, status, category, lifecycle]);

  const load = useCallback(async () => {
    const p = params();
    p.set("page", String(page));
    p.set("page_size", String(PAGE_SIZE));
    try {
      setData(await api<Page<Obligation>>(`/obligations?${p}`));
      setSelected(new Set());
    } catch {
      setMsg({ kind: "error", text: "No pudimos cargar las obligaciones." });
    }
  }, [params, page]);

  useEffect(() => {
    api<CatalogItem[]>("/categories").then(setCategories).catch(() => null);
    const initial = new URLSearchParams(window.location.search).get("status");
    if (initial && initial in STATUS_STYLES) setStatus(initial);
  }, []);
  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  async function bulkArchive() {
    if (!window.confirm(`¿Archivar ${selected.size} obligación(es)? Dejarán de generar alertas.`)) return;
    try {
      const r = await api<{ updated: number }>("/obligations/bulk", {
        method: "POST", body: JSON.stringify({ ids: [...selected], action: "archive" }),
      });
      setMsg({ kind: "success", text: `${r.updated} obligación(es) archivada(s).` });
      await load();
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos archivar." });
    }
  }

  function toggle(id: string) {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  }

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Obligaciones</h1>
        <div className="flex gap-2">
          {can("data:import") && (
            <Link href="/app/obligaciones/importar" className={buttonVariants({ variant: "outline" })}>
              <Upload className="h-4 w-4" aria-hidden /> Importar
            </Link>
          )}
          {can("data:export") && (
            <Button variant="outline" onClick={() => downloadFile(`/obligations/export.csv?${params()}`, "obligaciones.csv").catch(() => setMsg({ kind: "error", text: "No pudimos exportar." }))}>
              <Download className="h-4 w-4" aria-hidden /> Exportar CSV
            </Button>
          )}
          {canWrite && (
            <Link href="/app/obligaciones/nueva" className={buttonVariants()}>
              <Plus className="h-4 w-4" aria-hidden /> Nueva obligación
            </Link>
          )}
        </div>
      </div>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}

      <div className="grid gap-3 sm:grid-cols-[1fr_180px_200px_150px]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden />
          <Input aria-label="Buscar" placeholder="Buscar por nombre, código, proveedor o etiqueta" className="pl-9" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        </div>
        <Select aria-label="Estado" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">Todos los estados</option>
          {(["vigente", "proximo", "alerta", "critico", "vencido"] as const).map((s) => <option key={s} value={s}>{STATUS_STYLES[s].label}</option>)}
        </Select>
        <Select aria-label="Categoría" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">Todas las categorías</option>
          {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </Select>
        <Select aria-label="Situación" value={lifecycle} onChange={(e) => { setLifecycle(e.target.value); setPage(1); }}>
          <option value="activa">Activas</option>
          <option value="archivada">Archivadas</option>
          <option value="cancelada">Canceladas</option>
          <option value="todas">Todas</option>
        </Select>
      </div>

      {canWrite && selected.size > 0 && (
        <div className="flex items-center gap-3 rounded-lg border border-electric-500/30 bg-blue-50 px-4 py-2 text-sm dark:bg-navy-800">
          {selected.size} seleccionada(s)
          <Button size="sm" variant="outline" onClick={bulkArchive}>Archivar</Button>
        </div>
      )}

      <Card>
        {!data ? (
          <p className="p-6 text-sm text-slate-500" aria-live="polite">Cargando…</p>
        ) : data.items.length === 0 ? (
          <div className="p-10 text-center">
            <p className="font-medium">No hay obligaciones con estos filtros.</p>
            {canWrite && lifecycle === "activa" && !q && !status && !category && (
              <p className="mt-2 text-sm text-slate-500">Registra tu primer vencimiento para empezar a recibir alertas.</p>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  {canWrite && <th className="w-10 px-4 py-3"><span className="sr-only">Seleccionar</span></th>}
                  <th className="px-4 py-3">Obligación</th>
                  <th className="px-4 py-3">Vence</th>
                  <th className="px-4 py-3">Estado</th>
                  <th className="hidden px-4 py-3 md:table-cell">Responsable</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.items.map((o) => (
                  <tr key={o.id} className="hover:bg-slate-50 dark:hover:bg-navy-800/50">
                    {canWrite && (
                      <td className="px-4 py-3">
                        <input type="checkbox" aria-label={`Seleccionar ${o.name}`} checked={selected.has(o.id)} onChange={() => toggle(o.id)} disabled={o.lifecycle !== "activa"} />
                      </td>
                    )}
                    <td className="px-4 py-3">
                      <Link href={`/app/obligaciones/${o.id}`} className="font-medium text-navy-900 hover:underline dark:text-white">{o.name}</Link>
                      <p className="text-xs text-slate-500">{o.category.name}{o.code ? ` · ${o.code}` : ""}</p>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      {formatDate(o.due_date)}
                      {o.lifecycle === "activa" && <p className="text-xs text-slate-500">{daysLabel(o.days_remaining)}</p>}
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={o.status} /></td>
                    <td className="hidden px-4 py-3 md:table-cell">{o.owner?.full_name ?? <span className="text-slate-400">Sin asignar</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {data && data.total > PAGE_SIZE && (
        <nav className="flex items-center justify-between text-sm" aria-label="Paginación">
          <span className="text-slate-500">{data.total} resultados</span>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
            <span>Página {page} de {pages}</span>
            <Button size="sm" variant="outline" disabled={page >= pages} onClick={() => setPage(page + 1)}>Siguiente</Button>
          </div>
        </nav>
      )}
    </div>
  );
}
