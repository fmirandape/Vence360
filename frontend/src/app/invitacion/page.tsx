"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Alert, AuthShell } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";
import { api, ApiError, fieldErrors, saveSession, type TokenPair } from "@/lib/api";

function AcceptForm() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setError(null);
    try {
      const tokens = await api<TokenPair>("/auth/accept-invite", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ token, full_name: f.get("full_name") || null, password: f.get("password") || null }),
      });
      saveSession(tokens);
      router.push("/app");
    } catch (err) {
      setErrors(fieldErrors(err));
      setError(err instanceof ApiError && err.code !== "validation_error" ? err.message : null);
    }
  }

  return (
    <>
      {error && <Alert>{error}</Alert>}
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <Label htmlFor="full_name">Tu nombre</Label>
          <Input id="full_name" name="full_name" autoComplete="name" />
        </div>
        <div>
          <Label htmlFor="password">Crea una contraseña</Label>
          <Input id="password" name="password" type="password" autoComplete="new-password" />
          <p className="mt-1 text-xs text-slate-500">Si ya tienes cuenta en Vence360, déjala vacía.</p>
          <FieldError>{errors.password}</FieldError>
        </div>
        <p className="text-xs text-slate-500">Al continuar autorizas el tratamiento de tus datos según la política de privacidad.</p>
        <Button type="submit" className="w-full">Aceptar invitación</Button>
      </form>
    </>
  );
}

export default function InvitePage() {
  return (
    <AuthShell title="Únete a tu equipo en Vence360">
      <Suspense><AcceptForm /></Suspense>
    </AuthShell>
  );
}
