"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, ApiError, type CatalogItem } from "@/lib/api";

export function CatalogManager({ kind, title, singular, editable }: {
  kind: "categories" | "locations" | "departments";
  title: string;
  singular: string;
  editable: boolean;
}) {
  const [items, setItems] = useState<CatalogItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => api<CatalogItem[]>(`/${kind}?include_inactive=true`).then(setItems), [kind]);
  useEffect(() => { load().catch(() => null); }, [load]);

  async function add(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const name = String(new FormData(form).get("name") ?? "").trim();
    if (!name) return;
    setError(null);
    try {
      await api(`/${kind}`, { method: "POST", body: JSON.stringify({ name }) });
      form.reset();
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No pudimos guardar.");
    }
  }

  async function toggle(item: CatalogItem) {
    setError(null);
    try {
      await api(`/${kind}/${item.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !item.is_active }) });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No pudimos actualizar.");
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
        {items.length === 0 && <p className="text-sm text-slate-500">Aún no hay registros.</p>}
        <ul className="flex flex-wrap gap-2">
          {items.map((i) => (
            <li key={i.id} className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-sm ${i.is_active ? "border-slate-300" : "border-dashed border-slate-300 text-slate-400"}`}>
              {i.name}
              {!i.is_active && <span className="text-xs">(inactiva)</span>}
              {editable && (
                <button className="text-xs text-electric-600 hover:underline" onClick={() => toggle(i)}>
                  {i.is_active ? "Desactivar" : "Activar"}
                </button>
              )}
            </li>
          ))}
        </ul>
        {editable && (
          <form onSubmit={add} className="flex gap-2">
            <label htmlFor={`new-${kind}`} className="sr-only">Nueva {singular}</label>
            <Input id={`new-${kind}`} name="name" placeholder={`Nueva ${singular}`} maxLength={120} />
            <Button type="submit" variant="outline">Agregar</Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
