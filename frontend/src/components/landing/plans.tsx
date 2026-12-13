"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { buttonVariants } from "@/components/ui/button";
import { api, type Plan } from "@/lib/api";
import { copFormatter, cn } from "@/lib/utils";

const FEATURE_LABELS: Record<string, string> = {
  email_alerts: "Alertas por correo",
  calendar: "Calendario",
  excel_import: "Importación desde Excel",
  advanced_reports: "Reportes avanzados",
  documents: "Gestión documental",
  custom_fields: "Campos personalizados",
  whatsapp_quota: "WhatsApp sujeto a cuota",
  advanced_audit: "Auditoría avanzada",
  webhooks: "Webhooks",
  api_access: "Acceso API",
  priority_support: "Soporte prioritario",
};

function featureList(p: Plan): string[] {
  const items = [`${p.max_obligations.toLocaleString("es-CO")} obligaciones activas`, `${p.max_users} usuario${p.max_users > 1 ? "s" : ""}`];
  for (const [k, v] of Object.entries(p.features)) {
    if (k === "dashboard") items.push("Dashboard básico");
    else if (v && FEATURE_LABELS[k]) items.push(FEATURE_LABELS[k]);
  }
  return items;
}

export function PlansSection() {
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<Plan[]>("/public/plans", { auth: false }).then(setPlans).catch(() => setError(true));
  }, []);

  return (
    <section id="planes" className="border-y border-slate-200 bg-white py-20 dark:border-slate-800 dark:bg-navy-900">
      <div className="mx-auto max-w-6xl px-4">
        <h2 className="text-3xl font-bold tracking-tight text-navy-900 dark:text-white">Planes y precios</h2>
        <p className="mt-3 text-slate-600 dark:text-slate-300">Precios mensuales en pesos colombianos. Todas las cuentas empiezan en el plan Free; cambia de plan cuando lo necesites.</p>
        {error && <p className="mt-8 text-sm text-red-600">No pudimos cargar los planes. Recarga la página.</p>}
        {!plans && !error && <p className="mt-8 text-sm text-slate-500" aria-live="polite">Cargando planes…</p>}
        {plans && (
          <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            {plans.map((p) => {
              const featured = p.code === "profesional";
              return (
                <div
                  key={p.code}
                  className={cn(
                    "flex flex-col rounded-2xl border p-6",
                    featured ? "border-electric-600 ring-2 ring-electric-600/20" : "border-slate-200 dark:border-slate-700",
                  )}
                >
                  <h3 className="font-semibold">{p.name}</h3>
                  <p className="mt-4">
                    <span className="text-3xl font-bold">{copFormatter.format(Number(p.price_monthly))}</span>
                    <span className="text-sm text-slate-500"> /mes</span>
                  </p>
                  <ul className="mt-6 flex-1 space-y-2 text-sm">
                    {featureList(p).map((f) => (
                      <li key={f} className="flex gap-2">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-brand" aria-hidden />
                        {f}
                      </li>
                    ))}
                  </ul>
                  <Link
                    href="/registro"
                    className={cn(buttonVariants({ variant: featured ? "default" : "outline" }), "mt-6 w-full")}
                  >
                    Comienza gratis
                  </Link>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
