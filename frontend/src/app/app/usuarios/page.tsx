"use client";

import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/app/session";
import { Alert } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { FieldError, Input, Label, Select } from "@/components/ui/input";
import { api, ApiError, fieldErrors } from "@/lib/api";

type Member = { membership_id: string; email: string; full_name: string; role: string; status: string; last_login_at: string | null };

const ROLES = [
  ["admin", "Administrador"], ["gestor", "Gestor"], ["consulta", "Consulta"], ["auditor", "Auditor"],
] as const;
const ROLE_LABEL = Object.fromEntries(ROLES);
const STATUS_LABEL: Record<string, string> = { active: "Activo", invited: "Invitado", disabled: "Desactivado" };

export default function UsersPage() {
  const { can, me } = useSession();
  const [members, setMembers] = useState<Member[]>([]);
  const [msg, setMsg] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const manage = can("users:manage");

  const load = useCallback(() => api<Member[]>("/users").then(setMembers), []);
  useEffect(() => { load().catch(() => setMsg({ kind: "error", text: "No pudimos cargar los usuarios." })); }, [load]);

  async function invite(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const formEl = e.currentTarget;
    const f = new FormData(formEl);
    setMsg(null);
    setErrors({});
    try {
      await api("/users/invite", { method: "POST", body: JSON.stringify({ email: f.get("email"), full_name: f.get("full_name"), role: f.get("role") }) });
      formEl.reset();
      setMsg({ kind: "success", text: "Invitación enviada por correo." });
      await load();
    } catch (err) {
      setErrors(fieldErrors(err));
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos enviar la invitación." });
    }
  }

  async function update(m: Member, body: { role?: string; status?: string }) {
    if (body.status === "disabled" && !window.confirm(`¿Desactivar a ${m.full_name}? Perderá el acceso de inmediato.`)) return;
    setMsg(null);
    try {
      await api(`/users/${m.membership_id}`, { method: "PATCH", body: JSON.stringify(body) });
      await load();
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : "No pudimos actualizar el usuario." });
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Usuarios</h1>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}

      {manage && (
        <Card>
          <CardHeader><CardTitle>Invitar a una persona</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={invite} className="grid gap-3 md:grid-cols-[1fr_1fr_180px_auto] md:items-end">
              <div><Label htmlFor="full_name">Nombre</Label><Input id="full_name" name="full_name" required /><FieldError>{errors.full_name}</FieldError></div>
              <div><Label htmlFor="email">Correo</Label><Input id="email" name="email" type="email" required /><FieldError>{errors.email}</FieldError></div>
              <div><Label htmlFor="role">Rol</Label><Select id="role" name="role" defaultValue="gestor">{ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></div>
              <Button type="submit">Invitar</Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
              <tr><th className="px-6 py-3">Nombre</th><th className="px-6 py-3">Rol</th><th className="px-6 py-3">Estado</th><th className="px-6 py-3"><span className="sr-only">Acciones</span></th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {members.map((m) => {
                const self = m.email === me.email;
                return (
                  <tr key={m.membership_id}>
                    <td className="px-6 py-3"><p className="font-medium">{m.full_name}</p><p className="text-xs text-slate-500">{m.email}</p></td>
                    <td className="px-6 py-3">
                      {manage && !self ? (
                        <Select aria-label={`Rol de ${m.full_name}`} value={m.role} onChange={(e) => update(m, { role: e.target.value })} className="h-8 w-40">
                          {ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                        </Select>
                      ) : ROLE_LABEL[m.role]}
                    </td>
                    <td className="px-6 py-3">{STATUS_LABEL[m.status] ?? m.status}</td>
                    <td className="px-6 py-3 text-right">
                      {manage && !self && m.status === "active" && <Button size="sm" variant="ghost" onClick={() => update(m, { status: "disabled" })}>Desactivar</Button>}
                      {manage && !self && m.status === "disabled" && <Button size="sm" variant="ghost" onClick={() => update(m, { status: "active" })}>Reactivar</Button>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
