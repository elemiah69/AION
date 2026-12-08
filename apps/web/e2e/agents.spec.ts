import { expect, test } from "@playwright/test";

/**
 * Agents et assistant contre l'API locale. Aucun fournisseur IA n'est joignable en test :
 * on vérifie donc que l'envoi passe bien par le serveur et que l'erreur est affichée
 * honnêtement (aucune réponse simulée). Le flux de réponse est couvert par les tests backend.
 */
test("agents : 12 préconfigurés, création, modification, discussion", async ({ page }) => {
  await page.goto("/inscription");
  await page.getByLabel("Ton nom").fill("Koffi");
  await page.getByLabel("Adresse e-mail").fill(`e2e-agents-${Date.now()}@example.com`);
  await page.getByLabel("Mot de passe").fill("un-mot-de-passe-solide");
  await page.getByRole("button", { name: "Créer un compte" }).click();
  await expect(page.getByRole("heading", { name: "Bonjour Koffi" })).toBeVisible();

  await page.getByRole("link", { name: "Mes agents" }).click();
  await expect(page.getByRole("article")).toHaveCount(12);
  await expect(page.getByRole("article", { name: "Agent développeur" })).toBeVisible();

  // Désactiver puis réactiver
  const planner = page.getByRole("article", { name: "Agent planificateur" });
  await planner.getByRole("button", { name: "Désactiver" }).click();
  await expect(planner.getByText("Désactivé", { exact: true })).toBeVisible();
  await planner.getByRole("button", { name: "Activer" }).click();
  await expect(planner.getByText("Actif", { exact: true })).toBeVisible();

  // Création manuelle (scénario 2)
  await page.getByRole("link", { name: "Créer un agent" }).click();
  await page.getByLabel("Nom", { exact: true }).fill("Veille Gabon");
  await page.getByLabel("Domaine d'expertise").fill("Actualité économique");
  await page.getByLabel("Instructions", { exact: true }).fill("Tu résumes les articles que je te transmets.");
  await page.getByRole("button", { name: "Créer l'agent" }).click();
  await expect(page.getByRole("heading", { name: /Veille Gabon/ })).toBeVisible();
  await expect(page.getByText("Version 1.")).toBeVisible();

  await page.getByLabel("Instructions", { exact: true }).fill("Tu résumes les articles en cinq points.");
  await page.getByRole("button", { name: "Enregistrer", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("Agent enregistré.");
  await expect(page.getByText("Version 2.")).toBeVisible();

  // Discussion : sans clé de fournisseur, l'erreur est affichée et le message reste à renvoyer
  await page.getByRole("link", { name: "Mes agents" }).click();
  await page.getByRole("article", { name: "Veille Gabon" }).getByRole("button", { name: "Discuter" }).click();
  await expect(page).toHaveURL(/\/assistant\/[0-9a-f-]{36}$/);
  await page.getByLabel("Écris ton message…").fill("Bonjour");
  await page.getByRole("button", { name: "Envoyer" }).click();
  await expect(page.locator("main [role=alert]")).toHaveText("Aucune clé n'est configurée pour ce fournisseur.");
  await expect(page.getByLabel("Écris ton message…")).toHaveValue("Bonjour");

  await page.getByRole("link", { name: "Assistant IA" }).click();
  await expect(page.getByRole("navigation", { name: "Conversations" }).getByRole("link")).toHaveCount(1);
});
