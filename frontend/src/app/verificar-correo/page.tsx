"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { Alert, AuthShell } from "@/components/auth/auth-shell";
import { api, ApiError } from "@/lib/api";

function Verify() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"loading" | "ok" | "error">("loading");
  const [msg, setMsg] = useState("");
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) return;
    sent.current = true;
    api("/auth/verify-email", { method: "POST", auth: false, body: JSON.stringify({ token }) })
      .then(() => setState("ok"))
      .catch((err) => {
        setMsg(err instanceof ApiError ? err.message : "No pudimos verificar el correo.");
        setState("error");
      });
  }, [token]);

  if (state === "loading") return <p aria-live="polite">Verificando…</p>;
  if (state === "ok") return <Alert kind="success">Tu correo quedó verificado. <Link href="/app" className="underline">Ir a Vence360</Link></Alert>;
  return <Alert>{msg}</Alert>;
}

export default function VerifyPage() {
  return (
    <AuthShell title="Verificación de correo">
      <Suspense><Verify /></Suspense>
    </AuthShell>
  );
}
