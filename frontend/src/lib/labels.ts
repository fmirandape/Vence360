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

export const AUDIT_ACTIONS: Record<string, string> = {
  "auth.login": "Inicio de sesión",
  "auth.login_failed": "Intento de inicio de sesión fallido",
  "auth.login_blocked": "Cuenta bloqueada por intentos fallidos",
  "auth.logout": "Cierre de sesión",
  "auth.email_verified": "Correo verificado",
  "auth.password_changed": "Contraseña cambiada",
  "auth.password_reset": "Contraseña restablecida",
  "auth.password_reset_requested": "Solicitud de recuperación de contraseña",
  "auth.refresh_reuse_detected": "Reutilización de sesión detectada",
  "tenant.registered": "Registro de la organización",
  "tenant.updated": "Datos de la organización actualizados",
  "tenant.settings_updated": "Configuración de alertas actualizada",
  "user.invited": "Usuario invitado",
  "user.invite_accepted": "Invitación aceptada",
  "user.permissions_changed": "Rol o estado de usuario cambiado",
  "obligation.created": "Obligación creada",
  "obligation.updated": "Obligación editada",
  "obligation.owner_changed": "Responsable cambiado",
  "obligation.duplicated": "Obligación duplicada",
  "obligation.archived": "Obligación archivada",
  "obligation.canceled": "Obligación cancelada",
  "obligation.restored": "Obligación restaurada",
  "obligation.deleted": "Obligación eliminada",
  "obligation.commented": "Comentario agregado",
  "obligation.renewed": "Obligación renovada",
  "obligation.exported": "Exportación de obligaciones",
  "obligations.imported": "Importación de obligaciones",
  "notifications.engine_run": "Revisión manual de vencimientos",
  "notifications.preferences_updated": "Preferencias de aviso actualizadas",
  "audit.exported": "Exportación de auditoría",
  "categories.created": "Categoría creada",
  "categories.updated": "Categoría actualizada",
  "locations.created": "Sede creada",
  "locations.updated": "Sede actualizada",
  "departments.created": "Área creada",
  "departments.updated": "Área actualizada",
};

export const auditLabel = (action: string) => AUDIT_ACTIONS[action] ?? action;

const ENTITY_LABELS: Record<string, string> = {
  obligation: "Obligación", user: "Usuario", tenant: "Organización", tenant_settings: "Configuración",
  membership: "Membresía", import_job: "Importación", audit_log: "Auditoría", categories: "Categoría",
  locations: "Sede", departments: "Área",
};
export const entityLabel = (e: string) => ENTITY_LABELS[e] ?? e;
