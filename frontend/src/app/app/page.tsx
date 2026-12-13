"use client";

import { MailWarning } from "lucide-react";
import { useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

type Subscription = {
  status: string;
  trial_ends_at: string | null;
  plan: { name: string; max_obligations: number; max_users: number };
};

const ROLE_LABEL: Record<string, string> = { admin: "Administrador", gestor: "Gestor", consulta: "Consulta", auditor: "Auditor" };

export default function Home() {
  const { me, role } = useSession();
  const [sub, setSub] = useState<Subscription | null>(null);
  const [resent, setResent] = useState(false);

  useEffect(() => {
    api<Subscription>("/tenants/current/subscription").then(setSub).catch(() => setSub(null));
  }, []);

  async function resend() {
    await api("/auth/resend-verification", { method: "POST" });
    setResent(true);
  }

  const trialDays = sub?.trial_ends_at
    ? Math.max(0, Math.ceil((new Date(sub.trial_ends_at).getTime() - Date.now()) / 86_400_000))
    : null;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Hola, {me.full_name.split(" ")[0]}</h1>
        <p className="text-sm text-slate-600 dark:text-slate-300">
          {me.memberships[0].tenant_name} · {ROLE_LABEL[role] ?? role}
        </p>
      </div>

      {!me.email_verified && (
        <Alert kind="info">
          <span className="inline-flex flex-wrap items-center gap-2">
            <MailWarning className="h-4 w-4" aria-hidden />
            Confirma tu correo para asegurar que recibirás las alertas de vencimiento.
            {resent ? <strong>Te enviamos un nuevo enlace.</strong> : <Button size="sm" variant="outline" onClick={resend}>Reenviar enlace</Button>}
          </span>
        </Alert>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Tu plan</CardTitle></CardHeader>
          <CardContent>
            {sub ? (
              <dl className="grid grid-cols-2 gap-y-2 text-sm">
                <dt className="text-slate-500">Plan</dt><dd className="font-medium">{sub.plan.name}</dd>
                <dt className="text-slate-500">Estado</dt><dd>{sub.status === "trialing" ? "En periodo de prueba" : sub.status}</dd>
                {trialDays !== null && (<><dt className="text-slate-500">Prueba</dt><dd>{trialDays} días restantes</dd></>)}
                <dt className="text-slate-500">Obligaciones activas</dt><dd>hasta {sub.plan.max_obligations}</dd>
                <dt className="text-slate-500">Usuarios</dt><dd>hasta {sub.plan.max_users}</dd>
              </dl>
            ) : <p className="text-sm text-slate-500">Cargando…</p>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Próximos pasos</CardTitle></CardHeader>
          <CardContent>
            <ol className="list-decimal space-y-2 pl-5 text-sm text-slate-700 dark:text-slate-300">
              <li>Confirma tu correo.</li>
              <li>Revisa los umbrales de alerta en Configuración.</li>
              <li>Invita a tu equipo desde Usuarios.</li>
              <li>Registra tus obligaciones (módulo disponible en la siguiente etapa del MVP).</li>
            </ol>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
