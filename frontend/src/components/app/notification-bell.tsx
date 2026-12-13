"use client";

import { Bell } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";

/** Campana con el número de notificaciones sin leer; se actualiza cada minuto. */
export function NotificationBell() {
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api<{ unread: number }>("/notifications/unread-count")
        .then((r) => alive && setUnread(r.unread))
        .catch(() => undefined);
    load();
    const timer = setInterval(load, 60_000);
    const onChange = (e: Event) => setUnread((e as CustomEvent<number>).detail);
    window.addEventListener("v360:unread", onChange);
    return () => {
      alive = false;
      clearInterval(timer);
      window.removeEventListener("v360:unread", onChange);
    };
  }, []);

  const label = unread ? `Notificaciones, ${unread} sin leer` : "Notificaciones, ninguna sin leer";
  return (
    <Link
      href="/app/notificaciones"
      aria-label={label}
      title={label}
      className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800"
    >
      <Bell className="h-5 w-5" aria-hidden />
      {unread > 0 && (
        <span
          data-testid="unread-badge"
          className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white"
        >
          {unread > 99 ? "99+" : unread}
        </span>
      )}
    </Link>
  );
}
