import Link from "next/link";

import { Logo } from "@/components/logo";

export function LegalPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12">
      <Logo />
      <h1 className="mt-8 text-3xl font-bold text-navy-900 dark:text-white">{title}</h1>
      <p className="mt-3 rounded-lg border border-yellow-300 bg-yellow-50 px-3 py-2 text-sm text-yellow-900">
        Borrador para revisión legal. Este texto no ha sido validado por un abogado y no constituye una declaración de
        cumplimiento certificado.
      </p>
      <div className="prose mt-8 space-y-4 text-slate-700 dark:text-slate-300 [&_h2]:mt-8 [&_h2]:text-xl [&_h2]:font-semibold [&_h2]:text-navy-900 dark:[&_h2]:text-white">
        {children}
      </div>
      <Link href="/" className="mt-10 inline-block text-sm text-electric-600 hover:underline">Volver al inicio</Link>
    </div>
  );
}
