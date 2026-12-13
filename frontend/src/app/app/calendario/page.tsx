"use client";

import { CalendarDays, ChevronLeft, ChevronRight, List } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { StatusBadge, type Status } from "@/components/ui/status-badge";
import { api, type CalendarItem } from "@/lib/api";
import { daysLabel, formatDate } from "@/lib/labels";
import { cn } from "@/lib/utils";

const MONTHS = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
const WEEKDAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const DOT: Record<string, string> = {
  vencido: "border-l-red-600 bg-red-50", critico: "border-l-orange-700 bg-orange-50", alerta: "border-l-orange-500 bg-orange-50",
  proximo: "border-l-yellow-500 bg-yellow-50", vigente: "border-l-emerald-600 bg-emerald-50", inactivo: "border-l-slate-400 bg-slate-50",
};

const iso = (y: number, m: number, d: number) => `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

function todayBogota() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }).format(new Date());
}

export default function CalendarPage() {
  const today = todayBogota();
  const [year, setYear] = useState(Number(today.slice(0, 4)));
  const [month, setMonth] = useState(Number(today.slice(5, 7)) - 1);
  const [view, setView] = useState<"mes" | "lista">("mes");
  const [mine, setMine] = useState(false);
  const [items, setItems] = useState<CalendarItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (window.matchMedia("(max-width: 767px)").matches) setView("lista");
  }, []);

  const lastDay = new Date(year, month + 1, 0).getDate();
  const load = useCallback(() => {
    const qs = new URLSearchParams({ start: iso(year, month, 1), end: iso(year, month, lastDay) });
    if (mine) qs.set("mine", "true");
    api<CalendarItem[]>(`/calendar?${qs}`)
      .then((r) => { setItems(r); setError(null); })
      .catch(() => setError("No pudimos cargar el calendario."));
  }, [year, month, lastDay, mine]);
  useEffect(() => { load(); }, [load]);

  const byDay = useMemo(() => {
    const m = new Map<string, CalendarItem[]>();
    for (const i of items) m.set(i.due_date, [...(m.get(i.due_date) ?? []), i]);
    return m;
  }, [items]);

  function move(delta: number) {
    const d = new Date(year, month + delta, 1);
    setYear(d.getFullYear());
    setMonth(d.getMonth());
  }
  function goToday() {
    setYear(Number(today.slice(0, 4)));
    setMonth(Number(today.slice(5, 7)) - 1);
  }

  const lead = (new Date(year, month, 1).getDay() + 6) % 7; // lunes primero
  const cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: lastDay }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Calendario</h1>
        <div className="flex flex-wrap items-center gap-2">
          <label className="mr-2 flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Solo las mías
          </label>
          <div role="group" aria-label="Vista" className="flex rounded-lg border border-slate-300 dark:border-slate-700">
            <button onClick={() => setView("mes")} aria-pressed={view === "mes"} className={cn("flex items-center gap-1 px-3 py-1.5 text-sm", view === "mes" && "bg-navy-50 font-medium dark:bg-navy-800")}>
              <CalendarDays className="h-4 w-4" aria-hidden /> Mes
            </button>
            <button onClick={() => setView("lista")} aria-pressed={view === "lista"} className={cn("flex items-center gap-1 px-3 py-1.5 text-sm", view === "lista" && "bg-navy-50 font-medium dark:bg-navy-800")}>
              <List className="h-4 w-4" aria-hidden /> Lista
            </button>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <Button variant="outline" size="sm" onClick={() => move(-1)} aria-label="Mes anterior"><ChevronLeft className="h-4 w-4" aria-hidden /></Button>
        <h2 className="min-w-40 text-center text-lg font-semibold" aria-live="polite">{MONTHS[month]} {year}</h2>
        <Button variant="outline" size="sm" onClick={() => move(1)} aria-label="Mes siguiente"><ChevronRight className="h-4 w-4" aria-hidden /></Button>
        <Button variant="ghost" size="sm" onClick={goToday}>Hoy</Button>
        <span className="ml-auto text-sm text-slate-500">{items.length} vencimiento{items.length === 1 ? "" : "s"} este mes</span>
      </div>
      {error && <Alert>{error}</Alert>}

      {view === "mes" ? (
        <Card>
          <div className="grid grid-cols-7 border-b border-slate-200 text-center text-xs font-medium uppercase text-slate-500 dark:border-slate-800">
            {WEEKDAYS.map((w) => <div key={w} className="py-2">{w}</div>)}
          </div>
          <div className="grid grid-cols-7">
            {cells.map((day, idx) => {
              const key = day ? iso(year, month, day) : `x${idx}`;
              const list = day ? byDay.get(key) ?? [] : [];
              return (
                <div key={key} className={cn("min-h-28 border-b border-r border-slate-100 p-1.5 dark:border-slate-800", !day && "bg-slate-50/60 dark:bg-navy-900")}>
                  {day && (
                    <>
                      <p className={cn("mb-1 text-xs", key === today ? "inline-grid h-5 w-5 place-items-center rounded-full bg-electric-600 font-semibold text-white" : "text-slate-500")}>{day}</p>
                      <ul className="space-y-1">
                        {list.slice(0, 3).map((i) => (
                          <li key={i.id}>
                            <Link
                              href={`/app/obligaciones/${i.id}`}
                              title={`${i.name} · ${daysLabel(i.days_remaining)}`}
                              className={cn("block truncate rounded border-l-4 px-1.5 py-0.5 text-xs text-slate-800 hover:underline", DOT[i.status])}
                            >
                              {i.name}
                            </Link>
                          </li>
                        ))}
                        {list.length > 3 && <li className="text-xs text-slate-500">+{list.length - 3} más</li>}
                      </ul>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </Card>
      ) : (
        <Card>
          <CardContent className="pt-4">
            {items.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">No hay vencimientos en {MONTHS[month].toLowerCase()}.</p>
            ) : (
              <ul className="divide-y divide-slate-100 dark:divide-slate-800" aria-label="Vencimientos del mes">
                {items.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-center gap-3 py-3 text-sm">
                    <span className="w-24 font-medium tabular-nums">{formatDate(i.due_date)}</span>
                    <div className="min-w-0 flex-1">
                      <Link href={`/app/obligaciones/${i.id}`} className="font-medium hover:underline">{i.name}</Link>
                      <p className="text-xs text-slate-500">{i.category.name} · {i.owner_name ?? "Sin responsable"} · {daysLabel(i.days_remaining)}</p>
                    </div>
                    <StatusBadge status={i.status as Status} />
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      )}
      <p className="text-xs text-slate-500">El color del borde indica el estado; el detalle de cada obligación muestra la etiqueta completa.</p>
    </div>
  );
}
