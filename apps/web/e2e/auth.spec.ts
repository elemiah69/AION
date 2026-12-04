import { expect, test } from "@playwright/test";

/** Parcours réel contre l'API locale : inscription, tableau de bord, profil, déconnexion, connexion. */
test("inscription, profil, déconnexion puis reconnexion", async ({ page, context }) => {
  const email = `e2e-${Date.now()}@example.com`;
  const password = "un-mot-de-passe-solide";

  await page.goto("/");
  await expect(page).toHaveURL(/\/connexion$/);

  await page.getByRole("link", { name: "Créer un compte" }).click();
  await page.getByLabel("Ton nom").fill("Awa Test");
  await page.getByLabel("Adresse e-mail").fill(email);
  await page.getByLabel("Mot de passe").fill(password);
  await page.getByRole("button", { name: "Créer un compte" }).click();

  await expect(page.getByRole("heading", { name: "Bonjour Awa" })).toBeVisible();
  await expect(page.getByText("Ton briefing apparaîtra ici")).toBeVisible();

  // Les jetons ne sont pas lisibles par le JavaScript de la page.
  expect(await page.evaluate(() => document.cookie)).not.toContain("aion_");
  const cookies = await context.cookies();
  expect(cookies.find((c) => c.name === "aion_at")?.httpOnly).toBe(true);
  expect(cookies.find((c) => c.name === "aion_rt")?.httpOnly).toBe(true);

  await page.getByRole("link", { name: "Paramètres" }).click();
  await page.getByLabel("Ton nom").fill("Awa Modifiée");
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page.getByRole("status")).toHaveText("Profil enregistré.");

  await page.getByRole("link", { name: "Agenda" }).click();
  await expect(page.getByText("Cet espace arrive au sprint 5 du MVP.")).toBeVisible();

  await page.getByRole("button", { name: "Se déconnecter" }).click();
  await expect(page).toHaveURL(/\/connexion$/);
  await page.goto("/parametres");
  await expect(page).toHaveURL(/\/connexion$/);

  await page.getByLabel("Adresse e-mail").fill(email);
  await page.getByLabel("Mot de passe").fill("mauvais-mot-de-passe");
  await page.getByRole("button", { name: "Se connecter" }).click();
  await expect(page.locator("form [role=alert]")).toHaveText("Adresse e-mail ou mot de passe incorrect.");
  await expect(page.getByLabel("Adresse e-mail")).toHaveValue(email);

  await page.getByLabel("Mot de passe").fill(password);
  await page.getByRole("button", { name: "Se connecter" }).click();
  await expect(page.getByRole("heading", { name: "Bonjour Awa" })).toBeVisible();
});

test("un accès expiré est renouvelé par le cookie de rafraîchissement", async ({ page, context }) => {
  const email = `e2e-refresh-${Date.now()}@example.com`;
  await page.goto("/inscription");
  await page.getByLabel("Ton nom").fill("Kofi");
  await page.getByLabel("Adresse e-mail").fill(email);
  await page.getByLabel("Mot de passe").fill("un-mot-de-passe-solide");
  await page.getByRole("button", { name: "Créer un compte" }).click();
  await expect(page.getByRole("heading", { name: "Bonjour Kofi" })).toBeVisible();

  const before = (await context.cookies()).find((c) => c.name === "aion_rt")?.value;
  await context.clearCookies({ name: "aion_at" });
  await page.goto("/parametres");
  await expect(page).toHaveURL(/\/parametres$/);
  const after = (await context.cookies()).find((c) => c.name === "aion_rt")?.value;
  expect(after).toBeTruthy();
  expect(after).not.toBe(before);
});
