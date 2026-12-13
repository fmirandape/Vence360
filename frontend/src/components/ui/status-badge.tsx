import { cn } from "@/lib/utils";

/** Semáforo con etiqueta textual: el estado nunca depende solo del color. */
export const STATUS_STYLES = {
  vigente: { label: "Vigente", cls: "bg-emerald-100 text-emerald-800 ring-emerald-600/20" },
  informativo: { label: "Informativo", cls: "bg-blue-100 text-blue-800 ring-blue-600/20" },
  proximo: { label: "Próximo a vencer", cls: "bg-yellow-100 text-yellow-800 ring-yellow-600/30" },
  alerta: { label: "En alerta", cls: "bg-orange-100 text-orange-800 ring-orange-600/20" },
  critico: { label: "Crítico", cls: "bg-orange-200 text-orange-900 ring-orange-700/30" },
  vencido: { label: "Vencido", cls: "bg-red-100 text-red-800 ring-red-600/20" },
  inactivo: { label: "Inactivo", cls: "bg-slate-100 text-slate-700 ring-slate-500/20" },
} as const;

export type Status = keyof typeof STATUS_STYLES;

export function StatusBadge({ status, className }: { status: Status; className?: string }) {
  const s = STATUS_STYLES[status];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset", s.cls, className)}>
      <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-current" />
      {s.label}
    </span>
  );
}
