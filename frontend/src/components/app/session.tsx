"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { api, clearSession, hasSession, setActiveTenant, type Me } from "@/lib/api";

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

  const reload = useCallback(async () => {
    try {
      const data = await api<Me>("/auth/me");
      if (data.memberships[0]) setActiveTenant(data.memberships[0].tenant_id);
      setMe(data);
    } catch {
      clearSession();
      router.replace("/ingresar");
    }
  }, [router]);

  useEffect(() => {
    if (!hasSession()) {
      router.replace("/ingresar");
      return;
    }
    reload();
  }, [reload, router]);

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
