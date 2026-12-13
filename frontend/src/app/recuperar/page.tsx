"use client";

import Link from "next/link";
import { useState } from "react";

import { Alert, AuthShell } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";

export default function ForgotPage() {
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const r = await api<{ message: string }>("/auth/forgot-password", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ email: new FormData(e.currentTarget).get("email") }),
      });
      setDone(r.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell title="Recupera tu contraseña" subtitle="Te enviaremos un enlace para crear una nueva." footer={<Link href="/ingresar" className="text-electric-600 hover:underline">Volver a iniciar sesión</Link>}>
      {done ? <Alert kind="success">{done}</Alert> : (
        <>
          {error && <Alert>{error}</Alert>}
          <form onSubmit={onSubmit} className="space-y-4">
            <div>
              <Label htmlFor="email">Correo electrónico</Label>
              <Input id="email" name="email" type="email" required autoComplete="email" />
            </div>
            <Button type="submit" className="w-full" disabled={loading}>Enviar enlace</Button>
          </form>
        </>
      )}
    </AuthShell>
  );
}
