"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Alert, AuthShell } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";
import { api, ApiError, fieldErrors } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setErrors({});
    try {
      await api("/auth/reset-password", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ token, new_password: new FormData(e.currentTarget).get("password") }),
      });
      setDone(true);
    } catch (err) {
      setErrors(fieldErrors(err));
      setError(err instanceof ApiError && err.code !== "validation_error" ? err.message : null);
    }
  }

  if (done) return <Alert kind="success">Contraseña actualizada. <Link href="/ingresar" className="underline">Inicia sesión</Link>.</Alert>;
  return (
    <>
      {error && <Alert>{error}</Alert>}
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <Label htmlFor="password">Nueva contraseña</Label>
          <Input id="password" name="password" type="password" required autoComplete="new-password" />
          <p className="mt-1 text-xs text-slate-500">Mínimo 10 caracteres, con letras y números.</p>
          <FieldError>{errors.new_password}</FieldError>
        </div>
        <Button type="submit" className="w-full">Guardar contraseña</Button>
      </form>
    </>
  );
}

export default function ResetPage() {
  return (
    <AuthShell title="Crea una nueva contraseña">
      <Suspense><ResetForm /></Suspense>
    </AuthShell>
  );
}
