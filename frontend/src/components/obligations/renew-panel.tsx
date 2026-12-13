"use client";

import { useEffect, useState } from "react";

import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";
import { api, ApiError, fieldErrors, type Obligation } from "@/lib/api";
import { formatDate, PERIODICITY } from "@/lib/labels";

type Suggestion = { current_due_date: string; periodicity: string; suggested_due_date: string | null };

function todayBogota() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }).format(new Date());
}

/** Formulario para registrar una renovación con la fecha sugerida según la periodicidad. */
export function RenewPanel({ obligation, onDone, onCancel }: { obligation: Obligation; onDone: () => void; onCancel: () => void }) {
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api<Suggestion>(`/obligations/${obligation.id}/renewal-suggestion`).then(setSuggestion).catch(() => null);
  }, [obligation.id]);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const val = (k: string) => {
      const v = String(f.get(k) ?? "").trim();
      return v === "" ? null : v;
    };
    setErrors({});
    setError(null);
    setSaving(true);
    try {
      await api(`/obligations/${obligation.id}/renew`, {
        method: "POST",
        body: JSON.stringify({
          new_due_date: val("new_due_date"),
          renewed_on: val("renewed_on"),
          actual_cost: val("actual_cost")?.replace(/[.\s]/g, "").replace(",", ".") ?? null,
          reference: val("reference"),
          provider: val("provider"),
          notes: val("notes"),
        }),
      });
      onDone();
    } catch (err) {
      setErrors(fieldErrors(err));
      setError(err instanceof ApiError ? err.message : "No pudimos registrar la renovación.");
    } finally {
      setSaving(false);
    }
  }

  if (!suggestion) return <p className="text-sm text-slate-500">Cargando…</p>;
  return (
    <form onSubmit={submit} className="space-y-4" aria-label="Registrar renovación">
      {error && <Alert>{error}</Alert>}
      <p className="text-sm text-slate-600 dark:text-slate-300">
        Vencimiento actual: <strong>{formatDate(suggestion.current_due_date)}</strong> · Periodicidad:{" "}
        {PERIODICITY[suggestion.periodicity as keyof typeof PERIODICITY]}.{" "}
        {suggestion.suggested_due_date
          ? `Sugerimos ${formatDate(suggestion.suggested_due_date)} como nuevo vencimiento; puedes cambiarlo.`
          : "Es de única vez: indica la nueva fecha de vencimiento."}
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="new_due_date">Nuevo vencimiento *</Label>
          <Input id="new_due_date" name="new_due_date" type="date" required defaultValue={suggestion.suggested_due_date ?? ""} />
          <FieldError>{errors.new_due_date}</FieldError>
        </div>
        <div>
          <Label htmlFor="renewed_on">Fecha de renovación</Label>
          <Input id="renewed_on" name="renewed_on" type="date" max={todayBogota()} defaultValue={todayBogota()} />
          <FieldError>{errors.renewed_on}</FieldError>
        </div>
        <div>
          <Label htmlFor="actual_cost">Costo real (COP)</Label>
          <Input id="actual_cost" name="actual_cost" inputMode="decimal" placeholder="Ej. 1350000" />
          <FieldError>{errors.actual_cost}</FieldError>
        </div>
        <div>
          <Label htmlFor="reference">Referencia (póliza, factura o radicado)</Label>
          <Input id="reference" name="reference" maxLength={120} />
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="provider">Proveedor</Label>
          <Input id="provider" name="provider" maxLength={160} defaultValue={obligation.provider ?? ""} />
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="renew_notes">Observaciones</Label>
          <textarea
            id="renew_notes"
            name="notes"
            maxLength={5000}
            rows={3}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-navy-900"
          />
        </div>
      </div>
      <div className="flex gap-2">
        <Button type="submit" disabled={saving}>{saving ? "Guardando…" : "Registrar renovación"}</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancelar</Button>
      </div>
    </form>
  );
}
