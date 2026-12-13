"use client";

import { CheckCircle2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label, Select } from "@/components/ui/input";
import { api, ApiError, fieldErrors } from "@/lib/api";

const SIZES = [
  ["1-10", "1 a 10 personas"],
  ["11-50", "11 a 50 personas"],
  ["51-200", "51 a 200 personas"],
  ["201+", "Más de 200 personas"],
];

export function ContactForm() {
  const [sectors, setSectors] = useState<string[]>([]);
  const [kind, setKind] = useState<"demo" | "contacto">("demo");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api<string[]>("/auth/sectors", { auth: false }).then(setSectors).catch(() => setSectors(["Otro"]));
  }, []);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setLoading(true);
    setError(null);
    setErrors({});
    try {
      const r = await api<{ message: string }>("/public/contact", {
        method: "POST",
        auth: false,
        body: JSON.stringify({
          kind,
          name: f.get("name"),
          company: f.get("company"),
          email: f.get("email"),
          phone: f.get("phone") || null,
          sector: f.get("sector") || null,
          company_size: f.get("company_size") || null,
          message: f.get("message") || null,
          accept_privacy: f.get("accept_privacy") === "on",
          website: f.get("website") || null,
        }),
      });
      setSent(r.message);
    } catch (err) {
      setErrors(fieldErrors(err));
      if (err instanceof ApiError && err.status === 429) setError("Recibimos varias solicitudes desde tu conexión. Intenta de nuevo más tarde.");
      else setError(err instanceof ApiError && err.code !== "validation_error" ? err.message : "Revisa los campos marcados.");
    } finally {
      setLoading(false);
    }
  }

  if (sent) {
    return (
      <div role="status" className="rounded-2xl border border-emerald-200 bg-emerald-50 p-8 text-center text-emerald-900">
        <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" aria-hidden />
        <p className="mt-3 text-lg font-semibold">¡Gracias!</p>
        <p className="mt-1">{sent}</p>
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-700 dark:bg-navy-900" aria-label="Solicitud de demostración o contacto">
      {error && <Alert>{error}</Alert>}
      <div role="radiogroup" aria-label="Tipo de solicitud" className="flex gap-2 text-sm">
        {(
          [
            ["demo", "Quiero una demostración"],
            ["contacto", "Tengo una pregunta"],
          ] as const
        ).map(([value, label]) => (
          <label
            key={value}
            className={`flex-1 cursor-pointer rounded-lg border px-3 py-2 text-center focus-within:ring-2 focus-within:ring-electric-500/40 ${kind === value ? "border-electric-600 bg-blue-50 font-medium text-electric-600 dark:bg-navy-800 dark:text-white" : "border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300"}`}
          >
            <input type="radio" name="kind" value={value} checked={kind === value} onChange={() => setKind(value)} className="sr-only" />
            {label}
          </label>
        ))}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="c-name">Nombre</Label>
          <Input id="c-name" name="name" required autoComplete="name" />
          <FieldError>{errors.name}</FieldError>
        </div>
        <div>
          <Label htmlFor="c-company">Empresa</Label>
          <Input id="c-company" name="company" required autoComplete="organization" />
          <FieldError>{errors.company}</FieldError>
        </div>
        <div>
          <Label htmlFor="c-email">Correo</Label>
          <Input id="c-email" name="email" type="email" required autoComplete="email" />
          <FieldError>{errors.email}</FieldError>
        </div>
        <div>
          <Label htmlFor="c-phone">Teléfono (opcional)</Label>
          <Input id="c-phone" name="phone" type="tel" autoComplete="tel" />
          <FieldError>{errors.phone}</FieldError>
        </div>
        <div>
          <Label htmlFor="c-sector">Sector (opcional)</Label>
          <Select id="c-sector" name="sector" defaultValue="">
            <option value="">Selecciona</option>
            {sectors.map((s) => <option key={s}>{s}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="c-size">Tamaño (opcional)</Label>
          <Select id="c-size" name="company_size" defaultValue="">
            <option value="">Selecciona</option>
            {SIZES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
      </div>
      <div>
        <Label htmlFor="c-message">{kind === "demo" ? "¿Qué te gustaría ver? (opcional)" : "Tu pregunta"}</Label>
        <textarea
          id="c-message"
          name="message"
          rows={3}
          maxLength={2000}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-electric-500 focus:outline-none focus:ring-2 focus:ring-electric-500/30 dark:border-slate-700 dark:bg-navy-900 dark:text-slate-100"
        />
        <FieldError>{errors.message}</FieldError>
      </div>
      {/* Campo trampa para bots: oculto para personas y lectores de pantalla */}
      <div aria-hidden="true" className="absolute -left-[9999px] h-px w-px overflow-hidden">
        <label htmlFor="c-website">No llenes este campo</label>
        <input id="c-website" name="website" type="text" tabIndex={-1} autoComplete="off" />
      </div>
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" name="accept_privacy" required className="mt-1" />
        <span>
          Autorizo el tratamiento de mis datos para atender esta solicitud, según la{" "}
          <Link href="/privacidad" target="_blank" className="text-electric-600 underline">política de privacidad</Link> (Ley 1581 de 2012).
        </span>
      </label>
      <FieldError>{errors.accept_privacy}</FieldError>
      <Button type="submit" className="w-full" disabled={loading}>
        {loading ? "Enviando…" : kind === "demo" ? "Solicitar demostración" : "Enviar mensaje"}
      </Button>
    </form>
  );
}
