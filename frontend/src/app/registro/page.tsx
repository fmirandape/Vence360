"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, AuthShell } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label, Select } from "@/components/ui/input";
import { api, ApiError, fieldErrors, saveSession, type TokenPair } from "@/lib/api";

const TIMEZONES = ["America/Bogota", "America/Lima", "America/Mexico_City", "America/Santiago", "America/Panama", "America/New_York"];
const COUNTRIES = [
  ["CO", "Colombia"], ["PE", "Perú"], ["EC", "Ecuador"], ["MX", "México"], ["CL", "Chile"], ["PA", "Panamá"],
];

export default function RegisterPage() {
  const router = useRouter();
  const [sectors, setSectors] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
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
      const tokens = await api<TokenPair>("/auth/register", {
        method: "POST",
        auth: false,
        body: JSON.stringify({
          company_name: f.get("company_name"),
          tax_id: f.get("tax_id") || null,
          sector: f.get("sector"),
          admin_name: f.get("admin_name"),
          email: f.get("email"),
          phone: f.get("phone") || null,
          password: f.get("password"),
          country: f.get("country"),
          timezone: f.get("timezone"),
          accept_terms: f.get("accept_terms") === "on",
          accept_privacy: f.get("accept_privacy") === "on",
        }),
      });
      saveSession(tokens);
      router.push("/app?bienvenida=1");
    } catch (err) {
      setErrors(fieldErrors(err));
      setError(err instanceof ApiError && err.code !== "validation_error" ? err.message : "Revisa los campos marcados.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell
      title="Crea tu cuenta gratis"
      subtitle="Plan Free sin tarjeta de crédito. Tu empresa queda lista en minutos."
      footer={<>¿Ya tienes cuenta? <Link href="/ingresar" className="font-medium text-electric-600 hover:underline">Inicia sesión</Link></>}
    >
      {error && <Alert>{error}</Alert>}
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <fieldset className="space-y-4">
          <legend className="text-xs font-semibold uppercase tracking-wide text-slate-500">Tu empresa</legend>
          <div>
            <Label htmlFor="company_name">Nombre de la empresa</Label>
            <Input id="company_name" name="company_name" required autoComplete="organization" />
            <FieldError>{errors.company_name}</FieldError>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="tax_id">NIT (opcional)</Label>
              <Input id="tax_id" name="tax_id" placeholder="900123456-7" />
              <FieldError>{errors.tax_id}</FieldError>
            </div>
            <div>
              <Label htmlFor="sector">Sector</Label>
              <Select id="sector" name="sector" required defaultValue="">
                <option value="" disabled>Selecciona</option>
                {sectors.map((s) => <option key={s}>{s}</option>)}
              </Select>
              <FieldError>{errors.sector}</FieldError>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="country">País</Label>
              <Select id="country" name="country" defaultValue="CO">
                {COUNTRIES.map(([c, n]) => <option key={c} value={c}>{n}</option>)}
              </Select>
            </div>
            <div>
              <Label htmlFor="timezone">Zona horaria</Label>
              <Select id="timezone" name="timezone" defaultValue="America/Bogota">
                {TIMEZONES.map((t) => <option key={t}>{t}</option>)}
              </Select>
            </div>
          </div>
        </fieldset>
        <fieldset className="space-y-4 pt-2">
          <legend className="text-xs font-semibold uppercase tracking-wide text-slate-500">Administrador</legend>
          <div>
            <Label htmlFor="admin_name">Nombre completo</Label>
            <Input id="admin_name" name="admin_name" required autoComplete="name" />
            <FieldError>{errors.admin_name}</FieldError>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="email">Correo</Label>
              <Input id="email" name="email" type="email" required autoComplete="email" />
              <FieldError>{errors.email}</FieldError>
            </div>
            <div>
              <Label htmlFor="phone">Teléfono (opcional)</Label>
              <Input id="phone" name="phone" type="tel" autoComplete="tel" />
              <FieldError>{errors.phone}</FieldError>
            </div>
          </div>
          <div>
            <Label htmlFor="password">Contraseña</Label>
            <Input id="password" name="password" type="password" required autoComplete="new-password" aria-describedby="pw-help" />
            <p id="pw-help" className="mt-1 text-xs text-slate-500">Mínimo 10 caracteres, con letras y números.</p>
            <FieldError>{errors.password}</FieldError>
          </div>
        </fieldset>
        <div className="space-y-2 text-sm">
          <label className="flex items-start gap-2">
            <input type="checkbox" name="accept_terms" required className="mt-1" />
            <span>Acepto los <Link href="/terminos" target="_blank" className="text-electric-600 underline">términos y condiciones</Link>.</span>
          </label>
          <label className="flex items-start gap-2">
            <input type="checkbox" name="accept_privacy" required className="mt-1" />
            <span>Autorizo el tratamiento de mis datos según la <Link href="/privacidad" target="_blank" className="text-electric-600 underline">política de privacidad</Link> (Ley 1581 de 2012).</span>
          </label>
        </div>
        <Button type="submit" className="w-full" disabled={loading}>{loading ? "Creando tu cuenta…" : "Comienza gratis"}</Button>
      </form>
    </AuthShell>
  );
}
