import Link from "next/link";

export function Logo({ href = "/", light = false }: { href?: string; light?: boolean }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2 font-semibold tracking-tight" aria-label="Vence360, inicio">
      <span className="grid h-8 w-8 place-items-center rounded-lg bg-electric-600 text-sm font-bold text-white">V</span>
      <span className={light ? "text-white" : "text-navy-900 dark:text-white"}>
        Vence<span className="text-emerald-brand">360</span>
      </span>
    </Link>
  );
}
