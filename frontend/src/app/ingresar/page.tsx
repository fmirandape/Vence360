"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, AuthShell } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api, ApiError, saveSession, type TokenPair } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setLoading(true);
    setError(null);
    try {
      const tokens = await api<TokenPair>("/auth/login", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
      });
      saveSession(tokens);
      router.push("/app");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No pudimos iniciar sesión. Intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell
      title="Inicia sesión"
      subtitle="Bienvenido de nuevo a Vence360"
      footer={<>¿No tienes cuenta? <Link href="/registro" className="font-medium text-electric-600 hover:underline">Comienza gratis</Link></>}
    >
      {error && <Alert>{error}</Alert>}
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <div>
          <Label htmlFor="email">Correo electrónico</Label>
          <Input id="email" name="email" type="email" autoComplete="email" required />
        </div>
        <div>
          <div className="flex items-center justify-between">
            <Label htmlFor="password">Contraseña</Label>
            <Link href="/recuperar" className="mb-1.5 text-xs text-electric-600 hover:underline">¿La olvidaste?</Link>
          </div>
          <Input id="password" name="password" type="password" autoComplete="current-password" required />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>{loading ? "Ingresando…" : "Iniciar sesión"}</Button>
      </form>
    </AuthShell>
  );
}
