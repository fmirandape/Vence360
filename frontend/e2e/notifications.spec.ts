import { expect, test } from "@playwright/test";

function isoInDays(days: number) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

test("el motor genera un aviso interno y la campana lo muestra", async ({ page }, info) => {
  const email = `notif-${info.project.name}-${Date.now()}@empresaprueba.co`;
  await page.goto("/registro");
  await page.getByLabel("Nombre de la empresa").fill("Clínica Prueba SAS");
  await page.getByLabel("Sector").selectOption("Salud / consultorio");
  await page.getByLabel("Nombre completo").fill("Laura Pruebas");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill("ClaveE2E2026");
  await page.getByLabel(/términos y condiciones/).check();
  await page.getByLabel(/tratamiento de mis datos/).check();
  await page.getByRole("button", { name: "Comienza gratis" }).click();
  await expect(page.getByRole("heading", { name: "Hola, Laura" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Notificaciones, ninguna sin leer" })).toBeVisible();

  await page.goto("/app/obligaciones/nueva");
  await page.getByLabel("Nombre de la obligación *").fill("Habilitación sede norte");
  await page.getByLabel("Categoría *").selectOption({ label: "Permisos" });
  await page.getByLabel("Fecha de vencimiento *").fill(isoInDays(3));
  await page.getByLabel("Responsable principal").selectOption({ label: "Laura Pruebas" });
  await page.getByRole("button", { name: "Crear obligación" }).click();
  await expect(page.getByRole("heading", { name: "Habilitación sede norte" })).toBeVisible();

  await page.goto("/app/notificaciones");
  await page.getByRole("tab", { name: "Historial de envíos" }).click();
  await page.getByRole("button", { name: "Revisar vencimientos ahora" }).click();
  await expect(page.getByText(/2 avisos nuevos/)).toBeVisible();
  await expect(page.getByRole("cell", { name: /Habilitación sede norte/ }).first()).toBeVisible();
  await expect(page.getByTestId("unread-badge")).toHaveText("1");

  await page.getByRole("tab", { name: "Bandeja" }).click();
  const item = page.getByRole("list", { name: "Notificaciones" }).getByRole("listitem").first();
  await expect(item.getByText("Habilitación sede norte")).toBeVisible();
  await expect(item.getByText(/Faltan 3 días/)).toBeVisible();
  await item.getByRole("button", { name: "Marcar como leída" }).click();
  await expect(page.getByRole("link", { name: "Notificaciones, ninguna sin leer" })).toBeVisible();

  await page.getByRole("tab", { name: "Preferencias" }).click();
  await page.getByLabel(/Correo electrónico/).uncheck();
  await page.getByRole("button", { name: "Guardar preferencias" }).click();
  await expect(page.getByText("Preferencias guardadas.")).toBeVisible();
});
