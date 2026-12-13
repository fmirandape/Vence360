import { expect, test } from "@playwright/test";

function isoInDays(days: number) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}
const dmy = (iso: string) => iso.split("-").reverse().join("/");

test("tablero, calendario y renovación de una obligación anual", async ({ page }, info) => {
  const email = `ren-${info.project.name}-${Date.now()}@empresaprueba.co`;
  await page.goto("/registro");
  await page.getByLabel("Nombre de la empresa").fill("Ferretería Prueba SAS");
  await page.getByLabel("Sector").selectOption("Pyme");
  await page.getByLabel("Nombre completo").fill("Marta Pruebas");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill("ClaveE2E2026");
  await page.getByLabel(/términos y condiciones/).check();
  await page.getByLabel(/tratamiento de mis datos/).check();
  await page.getByRole("button", { name: "Comienza gratis" }).click();
  await expect(page.getByRole("heading", { name: "Hola, Marta" })).toBeVisible();

  const due = isoInDays(4);
  await page.goto("/app/obligaciones/nueva");
  await page.getByLabel("Nombre de la obligación *").fill("Póliza incendio bodega");
  await page.getByLabel("Categoría *").selectOption({ label: "Pólizas" });
  await page.getByLabel("Fecha de vencimiento *").fill(due);
  await page.getByLabel("Periodicidad").selectOption("anual");
  await page.getByRole("button", { name: "Crear obligación" }).click();
  await expect(page.getByRole("heading", { name: "Póliza incendio bodega" })).toBeVisible();

  // Tablero
  await page.goto("/app");
  const kpis = page.getByRole("region", { name: "Indicadores" });
  await expect(kpis.getByText("Obligaciones activas")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Próximos vencimientos" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Póliza incendio bodega" }).first()).toBeVisible();

  // Calendario (vista de lista)
  await page.goto("/app/calendario");
  await page.getByRole("button", { name: "Lista" }).click();
  if (due.slice(0, 7) !== isoInDays(0).slice(0, 7)) await page.getByRole("button", { name: "Mes siguiente" }).click();
  await expect(page.getByRole("list", { name: "Vencimientos del mes" }).getByText("Póliza incendio bodega")).toBeVisible();

  // Renovación desde la lista de pendientes
  await page.goto("/app/renovaciones");
  await page.getByRole("link", { name: "Renovar Póliza incendio bodega" }).click();
  const nextYear = `${Number(due.slice(0, 4)) + 1}${due.slice(4)}`;
  await expect(page.getByLabel("Nuevo vencimiento *")).toHaveValue(nextYear);
  await page.getByLabel("Costo real (COP)").fill("850000");
  await page.getByLabel(/Referencia/).fill("POL-INC-2027");
  await page.getByRole("button", { name: "Registrar renovación" }).click();
  await expect(page.getByText(/Renovación registrada/)).toBeVisible();
  await expect(page.getByText("Vigente").first()).toBeVisible();
  await expect(page.getByRole("table", { name: "Renovaciones de esta obligación" }).getByText(dmy(nextYear))).toBeVisible();

  await page.goto("/app/renovaciones");
  await expect(page.getByText("No hay obligaciones pendientes de renovar.")).toBeVisible();
  await expect(page.getByRole("table", { name: "Historial de renovaciones" }).getByText("Póliza incendio bodega")).toBeVisible();
});
