import { expect, test } from "@playwright/test";

function isoInDays(days: number) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

test("crear, consultar, comentar y archivar una obligación", async ({ page }, info) => {
  const email = `obl-${info.project.name}-${Date.now()}@empresaprueba.co`;
  await page.goto("/registro");
  await page.getByLabel("Nombre de la empresa").fill("Transportes Prueba SAS");
  await page.getByLabel("Sector").selectOption("Transporte");
  await page.getByLabel("Nombre completo").fill("Carlos Pruebas");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill("ClaveE2E2026");
  await page.getByLabel(/términos y condiciones/).check();
  await page.getByLabel(/tratamiento de mis datos/).check();
  await page.getByRole("button", { name: "Comienza gratis" }).click();
  await expect(page.getByRole("heading", { name: "Hola, Carlos" })).toBeVisible();

  await page.goto("/app/obligaciones/nueva");
  await page.getByLabel("Nombre de la obligación *").fill("SOAT camión placa ABC123");
  await page.getByLabel("Categoría *").selectOption({ label: "Documentación vehicular" });
  await page.getByLabel("Fecha de vencimiento *").fill(isoInDays(5));
  await page.getByLabel("Criticidad").selectOption("alta");
  await page.getByLabel("Responsable principal").selectOption({ label: "Carlos Pruebas" });
  await page.getByLabel("Etiquetas").fill("flota, camión");
  await page.getByRole("button", { name: "Crear obligación" }).click();

  await expect(page.getByRole("heading", { name: "SOAT camión placa ABC123" })).toBeVisible();
  await expect(page.getByText("Crítico").first()).toBeVisible();
  await expect(page.getByText("Faltan 5 días")).toBeVisible();

  await page.getByLabel("Nuevo comentario").fill("Cotización solicitada a la aseguradora");
  await page.getByRole("button", { name: "Comentar" }).click();
  await expect(page.getByText("Cotización solicitada a la aseguradora")).toBeVisible();

  await page.goto("/app/obligaciones");
  await expect(page.getByRole("link", { name: "SOAT camión placa ABC123" })).toBeVisible();
  await page.getByLabel("Buscar").fill("flota");
  await expect(page.getByRole("link", { name: "SOAT camión placa ABC123" })).toBeVisible();
  await page.getByLabel("Buscar").fill("no-existe-xyz");
  await expect(page.getByText("No hay obligaciones con estos filtros.")).toBeVisible();
  await page.getByLabel("Buscar").fill("");

  await page.getByRole("link", { name: "SOAT camión placa ABC123" }).click();
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Archivar" }).click();
  await expect(page.getByText("Archivada", { exact: true })).toBeVisible();
  await expect(page.getByText("Activa → Archivada")).toBeVisible();
  await expect(page.getByText("Inactivo").first()).toBeVisible();
});
