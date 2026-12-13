"use client";

import { CheckCircle2, Download, FileSpreadsheet, Upload } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError, downloadFile, type ImportJob, type ImportPreview, type ImportRow } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";

const ROW_STATUS: Record<ImportRow["status"], { label: string; cls: string }> = {
  valid: { label: "Lista para importar", cls: "bg-emerald-100 text-emerald-800" },
  duplicate: { label: "Posible duplicado", cls: "bg-yellow-100 text-yellow-800" },
  error: { label: "Con errores", cls: "bg-red-100 text-red-800" },
  imported: { label: "Importada", cls: "bg-blue-100 text-blue-800" },
};
const JOB_STATUS: Record<ImportJob["status"], string> = { preview: "Sin confirmar", completed: "Completada", canceled: "Cancelada" };

export default function ImportPage() {
  const { can } = useSession();
  const fileRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [filter, setFilter] = useState<"todas" | ImportRow["status"]>("todas");
  const [includeDup, setIncludeDup] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<ImportJob[]>([]);

  const loadHistory = () => api<ImportJob[]>("/imports").then(setHistory).catch(() => null);
  useEffect(() => { loadHistory(); }, []);

  if (!can("data:import")) return <Alert>No tienes permiso para importar obligaciones.</Alert>;

  async function upload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    setBusy(true);
    setError(null);
    try {
      const p = await api<ImportPreview>("/imports", { method: "POST", body });
      setPreview(p);
      setFilter(p.error_rows ? "error" : "todas");
      setIncludeDup(false);
      loadHistory();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No pudimos leer el archivo.");
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      setPreview(await api<ImportPreview>(`/imports/${preview.id}/confirm`, { method: "POST", body: JSON.stringify({ include_duplicates: includeDup }) }));
      setFilter("todas");
      loadHistory();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No pudimos importar.");
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (preview) await api(`/imports/${preview.id}/cancel`, { method: "POST" }).catch(() => null);
    setPreview(null);
    if (fileRef.current) fileRef.current.value = "";
    loadHistory();
  }

  const toImport = preview ? preview.valid_rows + (includeDup ? preview.duplicate_rows : 0) : 0;
  const overLimit = preview ? preview.active_obligations + toImport > preview.plan_limit : false;
  const rows = preview?.rows.filter((r) => filter === "todas" || r.status === filter) ?? [];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <Link href="/app/obligaciones" className="text-sm text-electric-600 hover:underline">← Obligaciones</Link>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Importar obligaciones</h1>
        <p className="text-sm text-slate-600 dark:text-slate-300">Sube un Excel (.xlsx) o CSV. Antes de crear nada verás una vista previa con los errores de cada fila.</p>
      </div>
      {error && <Alert>{error}</Alert>}

      {!preview && (
        <Card>
          <CardContent className="space-y-5 pt-6">
            <div className="flex flex-wrap items-center gap-3 rounded-lg bg-slate-50 p-4 text-sm dark:bg-navy-800">
              <FileSpreadsheet className="h-5 w-5 text-emerald-700" aria-hidden />
              <span className="flex-1">La plantilla trae tus categorías, sedes y áreas en listas desplegables, y una fila de ejemplo.</span>
              <Button variant="outline" size="sm" onClick={() => downloadFile("/imports/template.xlsx", "plantilla-vence360.xlsx").catch(() => setError("No pudimos descargar la plantilla."))}>
                <Download className="h-4 w-4" aria-hidden /> Descargar plantilla
              </Button>
            </div>
            <form onSubmit={upload} className="flex flex-wrap items-end gap-3">
              <div className="flex-1">
                <label htmlFor="file" className="mb-1 block text-sm font-medium">Archivo (máximo 2 MB y 1.000 filas)</label>
                <input id="file" ref={fileRef} type="file" required accept=".xlsx,.csv" className="block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-navy-50 file:px-3 file:py-2 file:text-sm" />
              </div>
              <Button type="submit" disabled={busy}><Upload className="h-4 w-4" aria-hidden />{busy ? "Validando…" : "Validar archivo"}</Button>
            </form>
          </CardContent>
        </Card>
      )}

      {preview && (
        <Card>
          <CardHeader><CardTitle>{preview.status === "completed" ? "Resultado de la importación" : "Vista previa"} · {preview.filename}</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {preview.status === "completed" && (
              <Alert kind="success">
                <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4" aria-hidden />
                  Se importaron {preview.imported_rows} obligaciones. <Link href="/app/obligaciones" className="underline">Ver obligaciones</Link></span>
              </Alert>
            )}
            <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              {[
                ["Filas leídas", preview.total_rows, "todas"],
                ["Listas para importar", preview.valid_rows, "valid"],
                ["Posibles duplicados", preview.duplicate_rows, "duplicate"],
                ["Con errores", preview.error_rows, "error"],
              ].map(([label, n, f]) => (
                <button key={f as string} onClick={() => setFilter(f as typeof filter)} aria-pressed={filter === f}
                  className={cn("rounded-lg border p-3 text-left", filter === f ? "border-electric-600 bg-blue-50 dark:bg-navy-800" : "border-slate-200 dark:border-slate-700")}>
                  <dt className="text-xs text-slate-500">{label}</dt><dd className="text-xl font-semibold tabular-nums">{n}</dd>
                </button>
              ))}
            </dl>

            <div className="max-h-[28rem] overflow-auto rounded-lg border border-slate-200 dark:border-slate-700">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Filas del archivo</caption>
                <thead className="sticky top-0 bg-white text-xs uppercase text-slate-500 dark:bg-navy-900">
                  <tr><th className="px-3 py-2">Fila</th><th className="px-3 py-2">Nombre</th><th className="px-3 py-2">Vence</th><th className="px-3 py-2">Estado</th><th className="px-3 py-2">Detalle</th></tr>
                </thead>
                <tbody>
                  {rows.length === 0 && <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No hay filas en este grupo.</td></tr>}
                  {rows.map((r) => (
                    <tr key={r.row} className="border-t border-slate-100 align-top dark:border-slate-800">
                      <td className="px-3 py-2 tabular-nums">{r.row}</td>
                      <td className="px-3 py-2">{r.obligation_id ? <Link href={`/app/obligaciones/${r.obligation_id}`} className="hover:underline">{r.name}</Link> : r.name ?? "—"}
                        {r.category && <p className="text-xs text-slate-500">{r.category}</p>}</td>
                      <td className="px-3 py-2 whitespace-nowrap">{r.due_date ? formatDate(r.due_date) : "—"}</td>
                      <td className="px-3 py-2"><span className={cn("whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium", ROW_STATUS[r.status].cls)}>{ROW_STATUS[r.status].label}</span></td>
                      <td className="px-3 py-2 text-xs text-slate-700 dark:text-slate-300">{r.errors.length ? <ul className="list-disc space-y-0.5 pl-4">{r.errors.map((e) => <li key={e}>{e}</li>)}</ul> : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {preview.status === "preview" ? (
              <div className="space-y-3">
                {preview.duplicate_rows > 0 && (
                  <label className="flex items-center gap-2 text-sm">
                    <input type="checkbox" checked={includeDup} onChange={(e) => setIncludeDup(e.target.checked)} />
                    {preview.duplicate_rows === 1 ? "Importar también el posible duplicado" : `Importar también los ${preview.duplicate_rows} posibles duplicados`}
                  </label>
                )}
                {overLimit && (
                  <Alert>Tu plan permite {preview.plan_limit} obligaciones activas y ya tienes {preview.active_obligations}. Reduce el archivo, archiva obligaciones o cambia de plan.</Alert>
                )}
                <p className="text-sm text-slate-600 dark:text-slate-300">Las filas con errores no se importan. Puedes corregirlas en el archivo y subirlo de nuevo.</p>
                <div className="flex gap-2">
                  <Button onClick={confirm} disabled={busy || toImport === 0 || overLimit}>{busy ? "Importando…" : `Importar ${toImport} ${toImport === 1 ? "obligación" : "obligaciones"}`}</Button>
                  <Button variant="ghost" onClick={cancel}>Cancelar</Button>
                </div>
              </div>
            ) : (
              <Button variant="outline" onClick={() => { setPreview(null); if (fileRef.current) fileRef.current.value = ""; }}>Importar otro archivo</Button>
            )}
          </CardContent>
        </Card>
      )}

      {history.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Importaciones recientes</CardTitle></CardHeader>
          <CardContent>
            <ul className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
              {history.map((h) => (
                <li key={h.id} className="flex flex-wrap items-center gap-3 py-2">
                  <span className="flex-1 truncate font-medium">{h.filename}</span>
                  <span className="text-xs text-slate-500">{formatDateTime(h.created_at)}</span>
                  <span className="text-xs">{JOB_STATUS[h.status]}{h.status === "completed" ? ` · ${h.imported_rows} importadas` : ""}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
