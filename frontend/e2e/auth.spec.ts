import { expect, test } from "@playwright/test";

test("la landing muestra la propuesta de valor y los planes", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Controla tus vencimientos");
  await expect(page.getByRole("heading", { name: "Planes y precios" })).toBeVisible();
  await expect(page.getByText("$ 29.900")).toBeVisible();
});

test("registro, cierre de sesión e inicio de sesión", async ({ page }, info) => {
  const email = `e2e-${info.project.name}-${Date.now()}@empresaprueba.co`;
  await page.goto("/registro");
  await page.getByLabel("Nombre de la empresa").fill("Empresa Prueba E2E SAS");
  await page.getByLabel("Sector").selectOption("Tecnología");
  await page.getByLabel("Nombre completo").fill("Laura Pruebas");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill("ClaveE2E2026");
  await page.getByLabel(/términos y condiciones/).check();
  await page.getByLabel(/tratamiento de mis datos/).check();
  await page.getByRole("button", { name: "Comienza gratis" }).click();

  await expect(page).toHaveURL(/\/app/);
  await expect(page.getByRole("heading", { name: "Hola, Laura" })).toBeVisible();
  await expect(page.getByText("En periodo de prueba")).toBeVisible();

  await page.getByRole("button", { name: "Salir" }).click();
  await expect(page).toHaveURL(/\/ingresar/);

  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña").fill("ClaveE2E2026");
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("heading", { name: "Hola, Laura" })).toBeVisible();
});

test("credenciales inválidas muestran un error comprensible", async ({ page }) => {
  await page.goto("/ingresar");
  await page.getByLabel("Correo electrónico").fill("nadie@empresaprueba.co");
  await page.getByLabel("Contraseña").fill("ClaveIncorrecta1");
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toContainText("Correo o contraseña incorrectos");
});

test("las rutas privadas redirigen a iniciar sesión", async ({ page }) => {
  await page.goto("/app/usuarios");
  await expect(page).toHaveURL(/\/ingresar/);
});
