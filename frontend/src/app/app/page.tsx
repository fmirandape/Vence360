"use client";

import { AlertTriangle, MailWarning } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { MonthsChart } from "@/components/dashboard/months-chart";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge, type Status } from "@/components/ui/status-badge";
import { api, type CalendarItem, type Dashboard } from "@/lib/api";
import { daysLabel, formatDate } from "@/lib/labels";
import { cn, copFormatter } from "@/lib/utils";

type Subscription = {
  status: string;
  trial_ends_at: string | null;
  plan: { name: string; max_obligations: number; max_users: number };
};

const ROLE_LABEL: Record<string, string> = { admin: "Administrador", gestor: "Gestor", consulta: "Consulta", auditor: "Auditor" };
const STATUS_ORDER: Status[] = ["vencido", "critico", "alerta", "proximo", "vigente"];
const STATUS_BAR: Record<string, string> = {
  vencido: "bg-red-600", critico: "bg-orange-700", alerta: "bg-orange-500", proximo: "bg-yellow-500", vigente: "bg-emerald-600",
};

function Stat({ label, value, href, tone }: { label: string; value: React.ReactNode; href?: string; tone?: "danger" }) {
  const body = (
    <>
      <p className="text-xs text-slate-500">{label}</p>
      <p className={cn("mt-1 text-2xl font-semibold tabular-nums", tone === "danger" ? "text-red-700" : "text-navy-900 dark:text-white")}>{value}</p>
    </>
  );
  const cls = "block rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-navy-900";
  return href ? <Link href={href} className={cn(cls, "hover:border-electric-500")}>{body}</Link> : <div className={cls}>{body}</div>;
}

function ItemList({ items, empty }: { items: CalendarItem[]; empty: string }) {
  if (!items.length) return <p className="text-sm text-slate-500">{empty}</p>;
  return (
    <ul className="divide-y divide-slate-100 dark:divide-slate-800">
      {items.map((i) => (
        <li key={i.id} className="flex items-center gap-3 py-2 text-sm">
          <div className="min-w-0 flex-1">
            <Link href={`/app/obligaciones/${i.id}`} className="font-medium hover:underline">{i.name}</Link>
            <p className="text-xs text-slate-500">{i.category.name} · {formatDate(i.due_date)} · {i.owner_name ?? "Sin responsable"}</p>
          </div>
          <span className="whitespace-nowrap text-xs text-slate-600">{daysLabel(i.days_remaining)}</span>
          <StatusBadge status={i.status as Status} />
        </li>
      ))}
    </ul>
  );
}

export default function Home() {
  const { me, role, can } = useSession();
  const [sub, setSub] = useState<Subscription | null>(null);
  const [resent, setResent] = useState(false);
  const [d, setD] = useState<Dashboard | null>(null);

  useEffect(() => {
    api<Subscription>("/tenants/current/subscription").then(setSub).catch(() => setSub(null));
    api<Dashboard>("/dashboard").then(setD).catch(() => null);
  }, []);

  async function resend() {
    await api("/auth/resend-verification", { method: "POST" });
    setResent(true);
  }

  const trialDays = sub?.trial_ends_at
    ? Math.max(0, Math.ceil((new Date(sub.trial_ends_at).getTime() - Date.now()) / 86_400_000))
    : null;
  const maxStatus = d ? Math.max(1, ...STATUS_ORDER.map((s) => d.by_status[s] ?? 0)) : 1;
  const maxCat = d ? Math.max(1, ...d.by_category.map((c) => c.total)) : 1;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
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

      {d && d.total_active === 0 && (
        <Card>
          <CardContent className="py-6 text-sm text-slate-600">
            Aún no registras obligaciones.
            {can("obligations:write") && (
              <Link href="/app/obligaciones/nueva" className={cn(buttonVariants({ size: "sm" }), "ml-3")}>Registrar la primera</Link>
            )}
          </CardContent>
        </Card>
      )}

      {d && d.total_active > 0 && (
        <>
          <section aria-label="Indicadores" className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Obligaciones activas" value={d.total_active} href="/app/obligaciones" />
            <Stat label="Vencen en los próximos 30 días" value={d.due_next_30} href="/app/calendario" />
            <Stat label="Vencidas" value={d.by_status.vencido ?? 0} href="/app/obligaciones?status=vencido" tone={d.by_status.vencido ? "danger" : undefined} />
            <Stat label="En riesgo a tu cargo" value={d.mine_at_risk} />
            <Stat label="Sin responsable" value={d.unassigned} />
            <Stat label="Valor estimado que vence en 90 días" value={copFormatter.format(Number(d.value_due_90_cop))} />
            <Stat label="Renovaciones últimos 30 días" value={d.renewals_last_30} href="/app/renovaciones" />
            <Stat label="Costo de esas renovaciones" value={copFormatter.format(Number(d.renewals_cost_last_30_cop))} />
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Estado de las obligaciones</CardTitle></CardHeader>
              <CardContent>
                <ul className="space-y-3">
                  {STATUS_ORDER.map((s) => {
                    const n = d.by_status[s] ?? 0;
                    return (
                      <li key={s}>
                        <Link href={`/app/obligaciones?status=${s}`} className="grid grid-cols-[150px_1fr_40px] items-center gap-3 rounded hover:bg-slate-50 dark:hover:bg-navy-800">
                          <StatusBadge status={s} />
                          <span className="h-2.5 rounded-full bg-slate-100 dark:bg-navy-800">
                            <span className={cn("block h-2.5 rounded-full", STATUS_BAR[s])} style={{ width: `${(n / maxStatus) * 100}%` }} />
                          </span>
                          <span className="text-right text-sm font-semibold tabular-nums">{n}</span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Vencimientos por mes</CardTitle></CardHeader>
              <CardContent><MonthsChart data={d.next_12_months} /></CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Próximos vencimientos</CardTitle></CardHeader>
              <CardContent><ItemList items={d.upcoming} empty="No hay vencimientos próximos." /></CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  {d.overdue.length > 0 && <AlertTriangle className="h-4 w-4 text-red-600" aria-hidden />} Vencidas sin renovar
                </CardTitle>
              </CardHeader>
              <CardContent><ItemList items={d.overdue} empty="No tienes obligaciones vencidas." /></CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader><CardTitle>Por categoría</CardTitle></CardHeader>
            <CardContent>
              <ul className="space-y-2">
                {d.by_category.map((c) => (
                  <li key={c.id} className="grid grid-cols-[minmax(120px,220px)_1fr_7.5rem] items-center gap-3 text-sm">
                    <span className="truncate">{c.name}</span>
                    <span className="h-2.5 rounded-full bg-slate-100 dark:bg-navy-800">
                      <span className="block h-2.5 rounded-full bg-electric-600" style={{ width: `${(c.total / maxCat) * 100}%` }} />
                    </span>
                    <span className="whitespace-nowrap tabular-nums">
                      <strong>{c.total}</strong>
                      {c.at_risk > 0 && <span className="ml-2 text-xs text-orange-700">{c.at_risk} en riesgo</span>}
                    </span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </>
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
              <li>Crea tus sedes y áreas en Configuración.</li>
              <li>Registra tus obligaciones con su responsable.</li>
            </ol>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
