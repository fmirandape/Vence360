import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Vence360 · Controla tus vencimientos", template: "%s · Vence360" },
  description:
    "Plataforma para registrar, controlar y recibir alertas de contratos, pólizas, licencias, permisos, impuestos y demás vencimientos de tu empresa.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es-CO">
      <body className="min-h-screen font-sans">{children}</body>
    </html>
  );
}
