import { expect, test } from "@playwright/test";

test("importar obligaciones desde CSV y revisar la auditoría", async ({ page }, info) => {
  const email = `imp-${info.project.name}-${Date.now()}@empresaprueba.co`;
  await page.goto("/registro");
  await page.getByLabel("Nombre de la empresa").fill("Contadores Prueba SAS");
  await page.getByLabel("Sector").selectOption("Firma contable");
  await page.getByLabel("Nombre completo").fill("Pedro Pruebas");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill("ClaveE2E2026");
  await page.getByLabel(/términos y condiciones/).check();
  await page.getByLabel(/tratamiento de mis datos/).check();
  await page.getByRole("button", { name: "Comienza gratis" }).click();
  await expect(page.getByRole("heading", { name: "Hola, Pedro" })).toBeVisible();

  await page.goto("/app/obligaciones");
  await page.getByRole("link", { name: "Importar" }).click();
  await expect(page.getByRole("heading", { name: "Importar obligaciones" })).toBeVisible();

  // La plantilla se descarga como Excel
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Descargar plantilla" }).click();
  expect((await download).suggestedFilename()).toBe("plantilla-vence360.xlsx");

  const csv = [
    "Nombre;Categoría;Fecha de vencimiento;Responsable (correo);Periodicidad",
    `Renovación cámara de comercio;Permisos;31/03/2027;${email};Anual`,
    "Declaración de renta;Impuestos;15/08/2027;;Única",
    "Fila con error;Categoría inventada;99/99/2027;;",
  ].join("\n");
  await page.getByLabel(/Archivo/).setInputFiles({ name: "obligaciones.csv", mimeType: "text/csv", buffer: Buffer.from(csv, "utf-8") });
  await page.getByRole("button", { name: "Validar archivo" }).click();

  const table = page.getByRole("table", { name: "Filas del archivo" });
  await expect(table.getByText(/no existe la categoría/)).toBeVisible();
  await page.getByRole("button", { name: /Filas leídas/ }).click();
  await expect(table.getByText("Declaración de renta")).toBeVisible();
  await page.getByRole("button", { name: "Importar 2 obligaciones" }).click();
  await expect(page.getByText("Se importaron 2 obligaciones.")).toBeVisible();

  await page.goto("/app/obligaciones");
  await expect(page.getByRole("link", { name: "Renovación cámara de comercio" })).toBeVisible();

  // Auditoría
  await page.goto("/app/auditoria");
  await expect(page.getByRole("heading", { name: "Auditoría" })).toBeVisible();
  await page.getByLabel("Acción").selectOption({ label: "Importación de obligaciones" });
  const row = page.getByRole("table", { name: "Eventos de auditoría" }).getByRole("row").nth(1);
  await expect(row.getByText("Pedro Pruebas")).toBeVisible();
  await row.getByRole("button", { name: /Ver detalle/ }).click();
  await expect(page.getByText("obligaciones.csv")).toBeVisible();
  const csvDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Exportar CSV" }).click();
  expect((await csvDownload).suggestedFilename()).toBe("auditoria-vence360.csv");
});
