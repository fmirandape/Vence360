"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

function label(ym: string) {
  const [y, m] = ym.split("-");
  return `${MONTHS[Number(m) - 1]} ${y}`;
}

/** Eje corto: solo el mes; el rango de años va en el pie de la figura. */
function tick(ym: string) {
  return MONTHS[Number(ym.split("-")[1]) - 1];
}

/** Vencimientos por mes (una sola serie: un color, sin leyenda; tabla accesible al lado). */
export function MonthsChart({ data }: { data: { month: string; total: number }[] }) {
  const rows = data.map((d) => ({ ...d, label: label(d.month) }));
  return (
    <figure>
      <div className="h-56" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: -20 }}>
            <CartesianGrid vertical={false} stroke="#e2e8f0" />
            <XAxis dataKey="month" tickFormatter={tick} tickLine={false} axisLine={false} fontSize={10} interval={0} tick={{ fill: "#64748b" }} />
            <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={11} tick={{ fill: "#64748b" }} />
            <Tooltip
              labelFormatter={(m) => label(String(m))}
              cursor={{ fill: "#f1f5f9" }}
              formatter={(v) => [`${v} vencimientos`, ""]}
              separator=""
              labelStyle={{ fontWeight: 600 }}
            />
            <Bar dataKey="total" fill="#1d4ed8" radius={[4, 4, 0, 0]} maxBarSize={28} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      {rows.length > 0 && (
        <figcaption className="mt-1 text-center text-xs text-slate-500">
          De {rows[0].label} a {rows[rows.length - 1].label}
        </figcaption>
      )}
      <table className="sr-only">
        <caption>Vencimientos por mes en los próximos 12 meses</caption>
        <tbody>
          {rows.map((r) => (
            <tr key={r.month}><th scope="row">{r.label}</th><td>{r.total}</td></tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
