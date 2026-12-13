import {
  BellRing,
  Building2,
  CalendarDays,
  FileSpreadsheet,
  History,
  LayoutDashboard,
  RefreshCcw,
  ShieldCheck,
  Users,
} from "lucide-react";
import Link from "next/link";

import { ContactForm } from "@/components/landing/contact-form";
import { PlansSection } from "@/components/landing/plans";
import { Logo } from "@/components/logo";
import { buttonVariants } from "@/components/ui/button";
import { StatusBadge, type Status } from "@/components/ui/status-badge";
import { cn } from "@/lib/utils";

const features = [
  { icon: LayoutDashboard, title: "Tablero ejecutivo", text: "Ve de un vistazo qué está vigente, qué está por vencer y qué ya venció." },
  { icon: BellRing, title: "Alertas anticipadas", text: "Avisos por correo 90, 60, 30, 15, 7, 3 y 1 día antes, configurables por tu empresa." },
  { icon: CalendarDays, title: "Calendario", text: "Todos los compromisos en vistas mensual, semanal y de agenda, exportables a ICS." },
  { icon: RefreshCcw, title: "Renovaciones con historial", text: "Registra cada renovación con costo y fecha sin perder el vencimiento anterior." },
  { icon: FileSpreadsheet, title: "Importa tu Excel", text: "Trae tus registros actuales con validación previa y errores por fila." },
  { icon: History, title: "Trazabilidad", text: "Auditoría de quién creó, cambió o renovó cada obligación." },
  { icon: Users, title: "Roles y permisos", text: "Administrador, gestor, consulta y auditor, cada uno con lo que necesita." },
  { icon: ShieldCheck, title: "Datos aislados por empresa", text: "Cada organización solo ve su información, con controles en la aplicación y en la base de datos." },
];

const categories = [
  "Contratos", "Licencias de software", "Pólizas y seguros", "Certificaciones", "Permisos",
  "Impuestos", "Mantenimientos", "Dominios y SSL", "Documentación vehicular", "Arrendamientos",
];

const sectors = [
  "Mipymes", "Firmas contables", "Consultorios médicos", "Transporte", "Propiedad horizontal",
  "Tecnología", "Firmas de abogados", "Empresas de servicios", "Mantenimiento", "Profesionales independientes",
];

const faqs = [
  { q: "¿Necesito tarjeta de crédito para empezar?", a: "No. El plan Free no pide tarjeta y te permite probar con hasta 5 obligaciones activas." },
  { q: "¿Puedo traer lo que tengo en Excel?", a: "Sí. Descargas una plantilla, la llenas o adaptas tu archivo, y el sistema valida cada fila antes de importar." },
  { q: "¿Vence360 conoce las fechas tributarias de mi empresa?", a: "No asumimos fechas legales. Tú registras tus obligaciones y nosotros te avisamos a tiempo." },
  { q: "¿Quién puede ver la información de mi empresa?", a: "Solo los usuarios que tu administrador invite, según su rol. Los datos de cada organización están aislados." },
  { q: "¿Puedo cambiar de plan?", a: "Sí. Puedes subir o bajar de plan cuando lo necesites; los precios están en pesos colombianos." },
];

const demoRows: { name: string; cat: string; date: string; status: Status }[] = [
  { name: "Póliza todo riesgo sede principal", cat: "Pólizas", date: "15/01/2027", status: "vigente" },
  { name: "Certificado SSL tienda en línea", cat: "Certificados SSL", date: "28/12/2026", status: "proximo" },
  { name: "Licencia de software contable", cat: "Licencias", date: "22/12/2026", status: "alerta" },
  { name: "Revisión técnico-mecánica vehículo", cat: "Vehicular", date: "17/12/2026", status: "critico" },
  { name: "Contrato de arrendamiento bodega", cat: "Arrendamientos", date: "05/12/2026", status: "vencido" },
];

export default function Landing() {
  return (
    <>
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/85 backdrop-blur dark:border-slate-800 dark:bg-navy-950/85">
        <nav className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4" aria-label="Principal">
          <Logo />
          <div className="hidden items-center gap-6 text-sm text-slate-600 md:flex dark:text-slate-300">
            <a href="#caracteristicas" className="hover:text-slate-900">Características</a>
            <a href="#sectores" className="hover:text-slate-900">Sectores</a>
            <a href="#planes" className="hover:text-slate-900">Planes</a>
            <a href="#preguntas" className="hover:text-slate-900">Preguntas</a>
            <a href="#demo" className="hover:text-slate-900">Contacto</a>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/ingresar" className={buttonVariants({ variant: "ghost", size: "sm" })}>Iniciar sesión</Link>
            <Link href="/registro" className={buttonVariants({ size: "sm" })}>Comienza gratis</Link>
          </div>
        </nav>
      </header>

      <main>
        <section className="bg-gradient-to-b from-navy-950 to-navy-800 text-white">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-20 md:grid-cols-2 md:py-28">
            <div>
              <p className="mb-4 inline-flex rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-emerald-300">
                Para empresas en Colombia
              </p>
              <h1 className="text-4xl font-bold leading-tight tracking-tight md:text-5xl">
                Controla tus vencimientos. <span className="text-emerald-400">Protege tu negocio.</span>
              </h1>
              <p className="mt-5 max-w-xl text-lg text-slate-300">
                Contratos, pólizas, licencias, permisos, impuestos y mantenimientos en un solo lugar, con alertas antes de
                que algo se venza. Deja atrás el Excel y los recordatorios por WhatsApp.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link href="/registro" className={buttonVariants({ size: "lg", variant: "success" })}>Comienza gratis</Link>
                <a href="#demo" className={cn(buttonVariants({ size: "lg", variant: "outline" }), "border-white/30 bg-transparent text-white hover:bg-white/10")}>
                  Solicita una demostración
                </a>
              </div>
              <p className="mt-4 text-sm text-slate-400">Sin tarjeta de crédito. Configuración en minutos.</p>
            </div>
            <div className="rounded-2xl bg-white p-5 text-slate-900 shadow-2xl ring-1 ring-white/10">
              <div className="mb-4 flex items-center justify-between">
                <p className="font-semibold">Próximos vencimientos</p>
                <span className="text-xs text-slate-500">Ejemplo ilustrativo</span>
              </div>
              <ul className="divide-y divide-slate-100">
                {demoRows.map((r) => (
                  <li key={r.name} className="flex items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">{r.name}</p>
                      <p className="text-xs text-slate-500">{r.cat} · vence {r.date}</p>
                    </div>
                    <StatusBadge status={r.status} />
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-20">
          <div className="grid gap-8 md:grid-cols-3">
            {[
              { t: "Evita multas y sanciones", d: "Un permiso o una obligación vencida puede costar mucho más que renovarla a tiempo." },
              { t: "Sin interrupciones", d: "Un dominio, una licencia o una póliza vencida puede detener tu operación." },
              { t: "Responsables claros", d: "Cada obligación tiene un responsable y un suplente que reciben los avisos." },
            ].map((b) => (
              <div key={b.t}>
                <h2 className="text-lg font-semibold text-navy-900 dark:text-white">{b.t}</h2>
                <p className="mt-2 text-slate-600 dark:text-slate-300">{b.d}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="caracteristicas" className="border-y border-slate-200 bg-white py-20 dark:border-slate-800 dark:bg-navy-900">
          <div className="mx-auto max-w-6xl px-4">
            <h2 className="text-3xl font-bold tracking-tight text-navy-900 dark:text-white">Todo lo que vence, bajo control</h2>
            <p className="mt-3 max-w-2xl text-slate-600 dark:text-slate-300">
              Registra cualquier compromiso con fecha: {categories.join(", ").toLowerCase()} y más.
            </p>
            <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {features.map(({ icon: Icon, title, text }) => (
                <div key={title} className="rounded-xl border border-slate-200 p-5 dark:border-slate-700">
                  <Icon className="h-6 w-6 text-electric-600" aria-hidden />
                  <h3 className="mt-3 font-semibold">{title}</h3>
                  <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="sectores" className="mx-auto max-w-6xl px-4 py-20">
          <div className="flex items-center gap-3">
            <Building2 className="h-6 w-6 text-emerald-brand" aria-hidden />
            <h2 className="text-3xl font-bold tracking-tight text-navy-900 dark:text-white">Hecho para tu sector</h2>
          </div>
          <p className="mt-3 max-w-2xl text-slate-600 dark:text-slate-300">
            Flexible para cualquier tipo de organización, sin desarrollos a la medida.
          </p>
          <ul className="mt-8 flex flex-wrap gap-2">
            {sectors.map((s) => (
              <li key={s} className="rounded-full border border-slate-300 bg-white px-4 py-1.5 text-sm dark:border-slate-700 dark:bg-navy-900">{s}</li>
            ))}
          </ul>
        </section>

        <PlansSection />

        <section id="preguntas" className="mx-auto max-w-3xl px-4 py-20">
          <h2 className="text-3xl font-bold tracking-tight text-navy-900 dark:text-white">Preguntas frecuentes</h2>
          <div className="mt-8 divide-y divide-slate-200 dark:divide-slate-800">
            {faqs.map((f) => (
              <details key={f.q} className="group py-4">
                <summary className="cursor-pointer list-none font-medium marker:hidden">
                  <span className="mr-2 inline-block transition group-open:rotate-90">›</span>
                  {f.q}
                </summary>
                <p className="mt-2 pl-5 text-slate-600 dark:text-slate-300">{f.a}</p>
              </details>
            ))}
          </div>
        </section>

        <section id="demo" className="scroll-mt-20 border-t border-slate-200 bg-slate-50 py-20 dark:border-slate-800 dark:bg-navy-950">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 md:grid-cols-5">
            <div className="md:col-span-2">
              <h2 className="text-3xl font-bold tracking-tight text-navy-900 dark:text-white">Solicita una demostración</h2>
              <p className="mt-3 text-slate-600 dark:text-slate-300">
                Cuéntanos qué vencimientos manejas hoy y te mostramos cómo quedarían en Vence360. También puedes escribirnos
                si tienes una pregunta.
              </p>
              <ul className="mt-6 space-y-2 text-sm text-slate-600 dark:text-slate-300">
                <li>• Te escribimos al correo que nos indiques.</li>
                <li>• Usamos tus datos solo para atender esta solicitud.</li>
                <li>• Si prefieres probar por tu cuenta, el plan Free no pide tarjeta.</li>
              </ul>
            </div>
            <div className="md:col-span-3">
              <ContactForm />
            </div>
          </div>
        </section>

        <section className="bg-navy-900 py-16 text-center text-white">
          <h2 className="text-3xl font-bold">Protege tu negocio hoy</h2>
          <p className="mt-3 text-slate-300">Crea tu cuenta gratis y registra tus primeros vencimientos en minutos.</p>
          <Link href="/registro" className={cn(buttonVariants({ size: "lg", variant: "success" }), "mt-8")}>Comienza gratis</Link>
        </section>
      </main>

      <footer className="border-t border-slate-200 py-10 text-sm text-slate-500 dark:border-slate-800">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 md:flex-row">
          <Logo />
          <nav className="flex gap-6" aria-label="Legal">
            <Link href="/terminos" className="hover:text-slate-900">Términos y condiciones</Link>
            <Link href="/privacidad" className="hover:text-slate-900">Política de privacidad</Link>
          </nav>
          <p>© {new Date().getFullYear()} Vence360</p>
        </div>
      </footer>
    </>
  );
}
