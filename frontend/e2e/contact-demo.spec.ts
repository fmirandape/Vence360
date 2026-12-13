import { expect, test } from "@playwright/test";

test("la landing recibe una solicitud de demostración", async ({ page }, info) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Solicita una demostración" }).click();
  const form = page.getByRole("form", { name: "Solicitud de demostración o contacto" });
  await expect(form).toBeVisible();

  // Sin consentimiento no se envía
  await form.getByLabel("Nombre").fill("Pedro Pruebas");
  await form.getByLabel("Empresa").fill(`Empresa E2E ${info.project.name}`);
  await form.getByLabel("Correo").fill(`demo-${info.project.name}-${Date.now()}@empresaprueba.co`);
  await form.getByLabel("Tamaño (opcional)").selectOption("11-50");
  await form.getByLabel("¿Qué te gustaría ver? (opcional)").fill("Alertas de pólizas y contratos.");
  await form.getByRole("button", { name: "Solicitar demostración" }).click();
  await expect(form.getByText("Debes aceptar la política de tratamiento de datos")).toBeVisible();

  await form.getByLabel(/tratamiento de mis datos/).check();
  await form.getByRole("button", { name: "Solicitar demostración" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Recibimos tu solicitud" })).toBeVisible();
});

const DEMO_PASSWORD = process.env.E2E_DEMO_PASSWORD;

test("la organización de demostración muestra datos ficticios y el aviso de entorno demo", async ({ page }) => {
  test.skip(!DEMO_PASSWORD, "Requiere E2E_DEMO_PASSWORD y haber ejecutado app.cli.seed_demo");
  await page.goto("/ingresar");
  await page.getByLabel("Correo electrónico").fill("consulta@empresademo.example");
  await page.getByLabel("Contraseña").fill(DEMO_PASSWORD!);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("note")).toContainText("Entorno de demostración");
  await page.goto("/app/obligaciones");
  await expect(page.getByText("Renovación de matrícula mercantil")).toBeVisible();
  await expect(page.getByText("50 resultados")).toBeVisible();
});
