"use client";

import { useEffect, useState } from "react";

import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label, Select } from "@/components/ui/input";
import { api, ApiError, fieldErrors, type CatalogItem, type Obligation } from "@/lib/api";
import { CRITICALITY, PERIODICITY } from "@/lib/labels";

type Member = { user_id: string; full_name: string; status: string };

function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      {...props}
      className="min-h-20 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-electric-500 focus:outline-none focus:ring-2 focus:ring-electric-500/30 dark:border-slate-700 dark:bg-navy-900"
    />
  );
}

export function ObligationForm({ initial, onSaved, submitLabel }: {
  initial?: Obligation;
  onSaved: (o: Obligation) => void;
  submitLabel: string;
}) {
  const [categories, setCategories] = useState<CatalogItem[]>([]);
  const [locations, setLocations] = useState<CatalogItem[]>([]);
  const [departments, setDepartments] = useState<CatalogItem[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [periodicity, setPeriodicity] = useState(initial?.periodicity ?? "unica");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api<CatalogItem[]>("/categories").then(setCategories).catch(() => null);
    api<CatalogItem[]>("/locations").then(setLocations).catch(() => null);
    api<CatalogItem[]>("/departments").then(setDepartments).catch(() => null);
    api<Member[]>("/users").then((m) => setMembers(m.filter((x) => x.status === "active"))).catch(() => null);
  }, []);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const str = (k: string) => {
      const v = String(f.get(k) ?? "").trim();
      return v === "" ? null : v;
    };
    const body = {
      name: str("name"), code: str("code"), description: str("description"), category_id: str("category_id"),
      subcategory: str("subcategory"), location_id: str("location_id"), department_id: str("department_id"),
      owner_id: str("owner_id"), backup_owner_id: str("backup_owner_id"), provider: str("provider"),
      start_date: str("start_date"), due_date: str("due_date"), renewal_date: str("renewal_date"),
      periodicity, custom_interval_days: periodicity === "personalizada" ? Number(f.get("custom_interval_days")) || null : null,
      criticality: str("criticality"), estimated_value: str("estimated_value"), currency: str("currency") ?? "COP",
      consequences: str("consequences"), notes: str("notes"),
      tags: (str("tags") ?? "").split(",").map((t) => t.trim()).filter(Boolean),
    };
    setSaving(true);
    setErrors({});
    setError(null);
    try {
      const saved = initial
        ? await api<Obligation>(`/obligations/${initial.id}`, { method: "PATCH", body: JSON.stringify(body) })
        : await api<Obligation>("/obligations", { method: "POST", body: JSON.stringify(body) });
      onSaved(saved);
    } catch (err) {
      setErrors(fieldErrors(err));
      setError(err instanceof ApiError && err.code !== "validation_error" ? err.message : "Revisa los campos marcados.");
    } finally {
      setSaving(false);
    }
  }

  const v = initial;
  return (
    <form onSubmit={onSubmit} className="space-y-6" noValidate>
      {error && <Alert>{error}</Alert>}
      <section className="grid gap-4 sm:grid-cols-6">
        <div className="sm:col-span-4">
          <Label htmlFor="name">Nombre de la obligación *</Label>
          <Input id="name" name="name" required defaultValue={v?.name} placeholder="Ej.: Póliza todo riesgo sede principal" />
          <FieldError>{errors.name}</FieldError>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="code">Código interno</Label>
          <Input id="code" name="code" defaultValue={v?.code ?? ""} />
          <FieldError>{errors.code}</FieldError>
        </div>
        <div className="sm:col-span-3">
          <Label htmlFor="category_id">Categoría *</Label>
          <Select id="category_id" name="category_id" required defaultValue={v?.category.id ?? ""} key={`c${categories.length}`}>
            <option value="" disabled>Selecciona</option>
            {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
          <FieldError>{errors.category_id}</FieldError>
        </div>
        <div className="sm:col-span-3">
          <Label htmlFor="subcategory">Subcategoría</Label>
          <Input id="subcategory" name="subcategory" defaultValue={v?.subcategory ?? ""} />
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-6">
        <div className="sm:col-span-2">
          <Label htmlFor="due_date">Fecha de vencimiento *</Label>
          <Input id="due_date" name="due_date" type="date" required defaultValue={v?.due_date} />
          <FieldError>{errors.due_date}</FieldError>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="start_date">Fecha de inicio</Label>
          <Input id="start_date" name="start_date" type="date" defaultValue={v?.start_date ?? ""} />
          <FieldError>{errors.start_date}</FieldError>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="renewal_date">Fecha de renovación</Label>
          <Input id="renewal_date" name="renewal_date" type="date" defaultValue={v?.renewal_date ?? ""} />
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="periodicity">Periodicidad</Label>
          <Select id="periodicity" value={periodicity} onChange={(e) => setPeriodicity(e.target.value)}>
            {Object.entries(PERIODICITY).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </Select>
        </div>
        {periodicity === "personalizada" && (
          <div className="sm:col-span-2">
            <Label htmlFor="custom_interval_days">Repetir cada (días)</Label>
            <Input id="custom_interval_days" name="custom_interval_days" type="number" min={1} defaultValue={v?.custom_interval_days ?? ""} />
            <FieldError>{errors.custom_interval_days}</FieldError>
          </div>
        )}
        <div className="sm:col-span-2">
          <Label htmlFor="criticality">Criticidad</Label>
          <Select id="criticality" name="criticality" defaultValue={v?.criticality ?? "media"}>
            {Object.entries(CRITICALITY).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </Select>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-6">
        <div className="sm:col-span-3">
          <Label htmlFor="owner_id">Responsable principal</Label>
          <Select id="owner_id" name="owner_id" defaultValue={v?.owner?.id ?? ""} key={`o${members.length}`}>
            <option value="">Sin asignar</option>
            {members.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name}</option>)}
          </Select>
          <FieldError>{errors.owner_id}</FieldError>
        </div>
        <div className="sm:col-span-3">
          <Label htmlFor="backup_owner_id">Responsable suplente</Label>
          <Select id="backup_owner_id" name="backup_owner_id" defaultValue={v?.backup_owner?.id ?? ""} key={`b${members.length}`}>
            <option value="">Sin asignar</option>
            {members.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name}</option>)}
          </Select>
          <FieldError>{errors.backup_owner_id}</FieldError>
        </div>
        <div className="sm:col-span-3">
          <Label htmlFor="location_id">Sede</Label>
          <Select id="location_id" name="location_id" defaultValue={v?.location?.id ?? ""} key={`l${locations.length}`}>
            <option value="">—</option>
            {locations.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
        </div>
        <div className="sm:col-span-3">
          <Label htmlFor="department_id">Área responsable</Label>
          <Select id="department_id" name="department_id" defaultValue={v?.department?.id ?? ""} key={`d${departments.length}`}>
            <option value="">—</option>
            {departments.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="provider">Proveedor</Label>
          <Input id="provider" name="provider" defaultValue={v?.provider ?? ""} />
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="estimated_value">Valor estimado</Label>
          <Input id="estimated_value" name="estimated_value" type="number" min={0} step="1" defaultValue={v?.estimated_value ?? ""} />
          <FieldError>{errors.estimated_value}</FieldError>
        </div>
        <div className="sm:col-span-2">
          <Label htmlFor="currency">Moneda</Label>
          <Select id="currency" name="currency" defaultValue={v?.currency ?? "COP"}>
            <option>COP</option><option>USD</option><option>EUR</option>
          </Select>
        </div>
      </section>

      <section className="grid gap-4">
        <div>
          <Label htmlFor="tags">Etiquetas</Label>
          <Input id="tags" name="tags" defaultValue={v?.tags.join(", ")} placeholder="Separadas por coma" />
          <FieldError>{errors.tags}</FieldError>
        </div>
        <div><Label htmlFor="description">Descripción</Label><Textarea id="description" name="description" defaultValue={v?.description ?? ""} /></div>
        <div><Label htmlFor="consequences">Consecuencias del incumplimiento</Label><Textarea id="consequences" name="consequences" defaultValue={v?.consequences ?? ""} /></div>
        <div><Label htmlFor="notes">Observaciones</Label><Textarea id="notes" name="notes" defaultValue={v?.notes ?? ""} /></div>
      </section>

      <Button type="submit" disabled={saving}>{saving ? "Guardando…" : submitLabel}</Button>
    </form>
  );
}
