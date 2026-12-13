"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { api, ApiError, clearSession, hasSession, setActiveTenant, type Me } from "@/lib/api";

type Session = {
  me: Me;
  tenantId: string;
  role: string;
  can: (perm: string) => boolean;
  reload: () => Promise<void>;
};

const SessionContext = createContext<Session | null>(null);

export function useSession() {
  const s = useContext(SessionContext);
  if (!s) throw new Error("useSession fuera de SessionProvider");
  return s;
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);

  const reload = useCallback(async () => {
    try {
      const data = await api<Me>("/auth/me");
      if (data.memberships[0]) setActiveTenant(data.memberships[0].tenant_id);
      setMe(data);
      setFailed(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearSession();
        router.replace("/ingresar");
      } else {
        setFailed(true); // error temporal: se conserva la sesión y se ofrece reintentar
      }
    }
  }, [router]);

  useEffect(() => {
    if (!hasSession()) {
      router.replace("/ingresar");
      return;
    }
    reload();
  }, [reload, router]);

  if (!me && failed) {
    return (
      <div className="grid min-h-screen place-items-center text-sm" role="alert">
        <div className="text-center">
          <p>No pudimos cargar tu sesión. Revisa tu conexión.</p>
          <button onClick={reload} className="mt-3 rounded-lg border border-slate-300 px-4 py-2 hover:bg-slate-100">Reintentar</button>
        </div>
      </div>
    );
  }
  if (!me) {
    return <div className="grid min-h-screen place-items-center text-sm text-slate-500" aria-live="polite">Cargando…</div>;
  }
  const membership = me.memberships[0];
  if (!membership) {
    return <div className="grid min-h-screen place-items-center text-sm">Tu usuario no pertenece a ninguna organización activa.</div>;
  }
  const value: Session = {
    me,
    tenantId: membership.tenant_id,
    role: membership.role,
    can: (perm) => membership.permissions.includes(perm),
    reload,
  };
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
