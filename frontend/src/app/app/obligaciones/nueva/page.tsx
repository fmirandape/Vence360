"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { ObligationForm } from "@/components/obligations/obligation-form";
import { Card, CardContent } from "@/components/ui/card";

export default function NewObligationPage() {
  const router = useRouter();
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <Link href="/app/obligaciones" className="text-sm text-electric-600 hover:underline">← Obligaciones</Link>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-navy-900 dark:text-white">Nueva obligación</h1>
      </div>
      <Card><CardContent className="pt-6">
        <ObligationForm submitLabel="Crear obligación" onSaved={(o) => router.push(`/app/obligaciones/${o.id}`)} />
      </CardContent></Card>
    </div>
  );
}
