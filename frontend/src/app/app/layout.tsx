"use client";

import {
  Menu,
  X,
  Bell, BarChart3, FlaskConical, Inbox, ShieldCheck, CalendarDays, CreditCard, FileText, HelpCircle, Home, ListChecks, LogOut, RefreshCcw, Settings, Users,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { NotificationBell } from "@/components/app/notification-bell";
import { SessionProvider, useSession } from "@/components/app/session";
import { Logo } from "@/components/logo";
import { api, clearSession } from "@/lib/api";
import { cn } from "@/lib/utils";

type NavItem = {
  href: string;
  label: string;
  icon: typeof Home;
  ready: boolean;
  perm?: string;
  superadmin?: boolean;
};

const NAV: NavItem[] = [
  { href: "/app", label: "Inicio", icon: Home, ready: true },
  { href: "/app/obligaciones", label: "Obligaciones", icon: ListChecks, ready: true },
  { href: "/app/calendario", label: "Calendario", icon: CalendarDays, ready: true },
  { href: "/app/renovaciones", label: "Renovaciones", icon: RefreshCcw, ready: true },
  { href: "/app/documentos", label: "Documentos", icon: FileText, ready: false },
  { href: "/app/notificaciones", label: "Notificaciones", icon: Bell, ready: true },
  { href: "/app/reportes", label: "Reportes", icon: BarChart3, ready: false },
  { href: "/app/usuarios", label: "Usuarios", icon: Users, ready: true },
  { href: "/app/auditoria", label: "Auditoría", icon: ShieldCheck, ready: true, perm: "audit:read" },
  { href: "/app/configuracion", label: "Configuración", icon: Settings, ready: true },
  { href: "/app/suscripcion", label: "Suscripción", icon: CreditCard, ready: false },
  { href: "/app/ayuda", label: "Ayuda", icon: HelpCircle, ready: false },
  { href: "/app/admin/solicitudes", label: "Solicitudes", icon: Inbox, ready: true, superadmin: true },
];

function isActive(pathname: string, href: string) {
  return href === "/app" ? pathname === "/app" : pathname === href || pathname.startsWith(`${href}/`);
}

function NavLinks({ pathname, onNavigate }: { pathname: string; onNavigate?: () => void }) {
  const { can, me } = useSession();
  return (
        <nav className="flex-1 space-y-0.5 px-3 py-2" aria-label="Menú principal">
          {NAV.filter((n) => (!n.perm || can(n.perm)) && (!n.superadmin || me.is_superadmin)).map(({ href, label, icon: Icon, ready }) =>
            ready ? (
              <Link
                key={href}
                href={href}
                onClick={onNavigate}
                aria-current={isActive(pathname, href) ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm",
                  isActive(pathname, href) ? "bg-navy-50 font-medium text-navy-900 dark:bg-navy-800 dark:text-white" : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800",
                )}
              >
                <Icon className="h-4 w-4" aria-hidden />
                {label}
              </Link>
            ) : (
              <span key={href} className="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-400" title="Disponible en próximas etapas">
                <Icon className="h-4 w-4" aria-hidden />
                {label}
                <span className="ml-auto text-[10px] uppercase">Pronto</span>
              </span>
            ),
          )}
        </nav>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { me } = useSession();
  const tenantName = me.memberships[0]?.tenant_name;
  const isDemo = Boolean(me.memberships[0]?.is_demo);
  const [menuOpen, setMenuOpen] = useState(false);

  async function logout() {
    const refresh = localStorage.getItem("v360.refresh");
    try {
      if (refresh) await api("/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: refresh }) });
    } finally {
      clearSession();
      router.replace("/ingresar");
    }
  }

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex dark:border-slate-800 dark:bg-navy-900">
        <div className="flex h-16 items-center px-5"><Logo href="/app" /></div>
        <NavLinks pathname={pathname} />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 md:px-8 dark:border-slate-800 dark:bg-navy-900">
          <div className="flex items-center gap-2 md:hidden">
            <button
              onClick={() => setMenuOpen(!menuOpen)}
              aria-expanded={menuOpen}
              aria-controls="mobile-nav"
              aria-label={menuOpen ? "Cerrar menú" : "Abrir menú"}
              className="rounded-lg p-2 hover:bg-slate-100 dark:hover:bg-navy-800"
            >
              {menuOpen ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
            </button>
            <Logo href="/app" />
          </div>
          <p className="hidden text-sm font-medium text-slate-700 md:block dark:text-slate-200">{tenantName}</p>
          <div className="flex items-center gap-3">
            <NotificationBell />
            <span className="hidden text-sm text-slate-500 sm:inline">{me.full_name}</span>
            <button onClick={logout} className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800">
              <LogOut className="h-4 w-4" aria-hidden /> Salir
            </button>
          </div>
        </header>
        {menuOpen && (
          <div id="mobile-nav" className="border-b border-slate-200 bg-white pb-2 md:hidden dark:border-slate-800 dark:bg-navy-900">
            <NavLinks pathname={pathname} onNavigate={() => setMenuOpen(false)} />
          </div>
        )}
        {isDemo && (
          <div role="note" className="flex items-start gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900 md:px-8">
            <FlaskConical className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            <p>
              <strong>Entorno de demostración.</strong> Todos los datos son ficticios y desde aquí no se envían correos ni
              invitaciones; los avisos solo aparecen dentro de la aplicación.
            </p>
          </div>
        )}
        <main className="flex-1 px-4 py-8 md:px-8">{children}</main>
      </div>
    </div>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionProvider>
      <Shell>{children}</Shell>
    </SessionProvider>
  );
}
