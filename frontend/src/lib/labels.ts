export const PERIODICITY = {
  unica: "Única", semanal: "Semanal", mensual: "Mensual", bimestral: "Bimestral", trimestral: "Trimestral",
  semestral: "Semestral", anual: "Anual", bienal: "Bienal", personalizada: "Personalizada",
} as const;

export const CRITICALITY = { baja: "Baja", media: "Media", alta: "Alta", critica: "Crítica" } as const;

export const LIFECYCLE = { activa: "Activa", archivada: "Archivada", cancelada: "Cancelada" } as const;

/** "2027-03-25" → "25/03/2027" sin desfases de zona horaria. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

export function daysLabel(days: number): string {
  if (days === 0) return "Vence hoy";
  if (days === 1) return "Vence mañana";
  if (days > 0) return `Faltan ${days} días`;
  if (days === -1) return "Venció ayer";
  return `Venció hace ${-days} días`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("es-CO", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "America/Bogota",
  }).format(new Date(iso));
}
