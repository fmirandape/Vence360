/**
 * Cliente de la API de Vence360.
 * El token de acceso vive en memoria; el refresh token en localStorage (ver ADR-006).
 */

const API = process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";
const REFRESH_KEY = "v360.refresh";
const TENANT_KEY = "v360.tenant";

let accessToken: string | null = null;

export type TokenPair = { access_token: string; refresh_token: string; expires_in: number };

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
  }
}

export function saveSession(tokens: TokenPair) {
  accessToken = tokens.access_token;
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
}

export function clearSession() {
  accessToken = null;
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(TENANT_KEY);
}

export function hasSession() {
  return typeof window !== "undefined" && !!localStorage.getItem(REFRESH_KEY);
}

export function setActiveTenant(id: string) {
  localStorage.setItem(TENANT_KEY, id);
}

let refreshing: Promise<boolean> | null = null;

async function refreshSession(): Promise<boolean> {
  const refresh = localStorage.getItem(REFRESH_KEY);
  if (!refresh) return false;
  refreshing ??= (async () => {
    try {
      const call = () =>
        fetch(`${API}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refresh }),
        });
      let r = await call();
      // Límite de solicitudes alcanzado: reintenta un par de veces antes de rendirse
      for (let i = 0; i < 2 && r.status === 429; i++) {
        await new Promise((ok) => setTimeout(ok, 1500 * (i + 1)));
        r = await call();
      }
      if (!r.ok) {
        // Solo un refresh rechazado (401/400) cierra la sesión; un 429 o un 5xx es temporal
        if (r.status === 401 || r.status === 400) clearSession();
        return false;
      }
      saveSession(await r.json());
      return true;
    } finally {
      setTimeout(() => (refreshing = null), 0);
    }
  })();
  return refreshing;
}

export async function api<T>(path: string, init: RequestInit & { auth?: boolean } = {}): Promise<T> {
  const { auth = true, ...rest } = init;
  if (auth && !accessToken && !(await refreshSession()) && hasSession()) {
    // El refresh falló por un motivo temporal (límite o red): no se cierra la sesión
    throw new ApiError(503, "session_unavailable", "No pudimos validar tu sesión. Intenta de nuevo en unos segundos.");
  }

  const doFetch = () => {
    const headers = new Headers(rest.headers);
    if (rest.body && !(rest.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    if (auth && accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    const tenant = typeof window !== "undefined" ? localStorage.getItem(TENANT_KEY) : null;
    if (auth && tenant) headers.set("X-Tenant-ID", tenant);
    return fetch(`${API}${path}`, { ...rest, headers });
  };

  let res = await doFetch();
  if (res.status === 401 && auth && (await refreshSession())) res = await doFetch();

  if (!res.ok) {
    let body: { error?: { code?: string; message?: string; details?: unknown } } = {};
    try {
      body = await res.json();
    } catch {
      /* respuesta sin JSON */
    }
    throw new ApiError(
      res.status,
      body.error?.code ?? "http_error",
      body.error?.message ?? "No pudimos completar la solicitud. Intenta de nuevo.",
      body.error?.details,
    );
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

/** Convierte errores de validación del backend en un mapa campo → mensaje. */
export function fieldErrors(err: unknown): Record<string, string> {
  if (!(err instanceof ApiError) || !Array.isArray(err.details)) return {};
  const out: Record<string, string> = {};
  for (const d of err.details as { loc: string[]; msg: string }[]) {
    const field = d.loc[d.loc.length - 1];
    out[field] = d.msg.replace(/^Value error, /, "");
  }
  return out;
}

export type Me = {
  id: string;
  email: string;
  full_name: string;
  is_superadmin: boolean;
  email_verified: boolean;
  memberships: { tenant_id: string; tenant_name: string; is_demo?: boolean; role: string; permissions: string[] }[];
};

export type Plan = {
  code: string;
  name: string;
  price_monthly: string;
  price_yearly: string;
  max_obligations: number;
  max_users: number;
  features: Record<string, unknown>;
};

/** Descarga un archivo autenticado (por ejemplo, la exportación CSV). */
export async function downloadFile(path: string, fallbackName: string) {
  if (!accessToken) await refreshSession();
  const headers = new Headers();
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const tenant = localStorage.getItem(TENANT_KEY);
  if (tenant) headers.set("X-Tenant-ID", tenant);
  const res = await fetch(`${API}${path}`, { headers });
  if (!res.ok) throw new ApiError(res.status, "download_failed", "No pudimos generar el archivo.");
  const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export type Ref = { id: string; name: string };
export type PersonRef = { id: string; full_name: string; email: string };
export type CatalogItem = { id: string; name: string; is_active: boolean; icon?: string | null; city?: string | null };
export type Page<T> = { items: T[]; total: number; page: number; page_size: number };

export type Obligation = {
  id: string;
  code: string | null;
  name: string;
  description: string | null;
  category: Ref;
  subcategory: string | null;
  location: Ref | null;
  department: Ref | null;
  owner: PersonRef | null;
  backup_owner: PersonRef | null;
  provider: string | null;
  start_date: string | null;
  due_date: string;
  renewal_date: string | null;
  periodicity: string;
  custom_interval_days: number | null;
  criticality: string;
  lifecycle: "activa" | "archivada" | "cancelada";
  status: "vigente" | "proximo" | "alerta" | "critico" | "vencido" | "inactivo";
  days_remaining: number;
  estimated_value: string | null;
  currency: string;
  consequences: string | null;
  notes: string | null;
  tags: string[];
  created_at: string;
  updated_at: string;
};

export type InboxItem = {
  id: string;
  obligation_id: string;
  obligation_name: string;
  kind: "anticipada" | "vencimiento" | "vencida";
  offset_days: number;
  days_remaining: number | null;
  due_date: string;
  status: string | null;
  escalated: boolean;
  created_at: string;
  read_at: string | null;
};
export type Inbox = { items: InboxItem[]; unread: number };
export type NotificationPrefs = { email_enabled: boolean; in_app_enabled: boolean };
export type Delivery = {
  id: string;
  obligation_id: string;
  obligation_name: string;
  recipient_name: string;
  recipient_email: string;
  channel: "email" | "in_app";
  kind: string;
  offset_days: number;
  due_date: string;
  escalated: boolean;
  status: "pending" | "sent" | "failed" | "skipped";
  attempts: number;
  scheduled_for: string;
  sent_at: string | null;
  last_error: string | null;
  created_at: string;
};
export type EngineStatus = {
  last_run_at: string | null;
  tenants: number | null;
  status_changes: number | null;
  queued: number | null;
  errors: number | null;
  pending_emails: number;
  failed_emails: number;
};

/** Avisa a la campana que el número de no leídas cambió. */
export function notifyUnreadChanged(unread: number) {
  window.dispatchEvent(new CustomEvent("v360:unread", { detail: unread }));
}

export type Renewal = {
  id: string;
  obligation_id: string;
  previous_due_date: string;
  new_due_date: string;
  renewed_on: string;
  actual_cost: string | null;
  currency: string;
  provider: string | null;
  reference: string | null;
  notes: string | null;
  renewed_by: PersonRef | null;
  created_at: string;
};
export type RenewalListItem = Renewal & { obligation_name: string; category: Ref };
export type RenewalPage = Page<RenewalListItem> & { total_cost_cop: string };
export type CalendarItem = {
  id: string;
  name: string;
  due_date: string;
  days_remaining: number;
  status: "vigente" | "proximo" | "alerta" | "critico" | "vencido" | "inactivo";
  criticality: string;
  category: Ref;
  owner_name: string | null;
};
export type Dashboard = {
  today: string;
  total_active: number;
  by_status: Record<string, number>;
  by_criticality: Record<string, number>;
  by_category: { id: string; name: string; total: number; at_risk: number }[];
  next_12_months: { month: string; total: number }[];
  due_next_30: number;
  unassigned: number;
  mine_at_risk: number;
  value_due_90_cop: string;
  renewals_last_30: number;
  renewals_cost_last_30_cop: string;
  upcoming: CalendarItem[];
  overdue: CalendarItem[];
};

export type ImportRow = {
  row: number;
  status: "valid" | "error" | "duplicate" | "imported";
  errors: string[];
  name: string | null;
  due_date: string | null;
  category: string | null;
  obligation_id?: string | null;
};
export type ImportJob = {
  id: string;
  filename: string;
  status: "preview" | "completed" | "canceled";
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  duplicate_rows: number;
  imported_rows: number;
  created_at: string;
  completed_at: string | null;
};
export type ImportPreview = ImportJob & { rows: ImportRow[]; plan_limit: number; active_obligations: number };
export type AuditItem = {
  id: string;
  user_id: string | null;
  user_name: string | null;
  user_email: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  result: string;
  ip: string | null;
  correlation_id: string | null;
  created_at: string;
};

export type ContactRequest = {
  id: string;
  kind: "demo" | "contacto";
  name: string;
  company: string;
  email: string;
  phone: string | null;
  sector: string | null;
  company_size: string | null;
  message: string | null;
  status: "nuevo" | "contactado" | "descartado";
  privacy_version: string;
  created_at: string;
};
export type ContactPage = { items: ContactRequest[]; total: number; new_count: number };
