import { expect, test } from "@playwright/test";

/**
 * Connexions et agenda contre l'API locale, avec des identifiants Google factices. Google n'est
 * pas joignable en test : on vérifie le départ vers sa page d'autorisation, les retours en
 * erreur et l'affichage honnête d'un compte non connecté. L'échange et la lecture sont couverts
 * par backend/tests/test_google.py.
 */
test("connexions : départ vers Google, retours en erreur, agenda vide, session renouvelée", async ({ page, context }) => {
  await page.goto("/inscription");
  await page.getByLabel("Ton nom").fill("Awa");
  await page.getByLabel("Adresse e-mail").fill(`e2e-google-${Date.now()}@example.com`);
  await page.getByLabel("Mot de passe").fill("un-mot-de-passe-solide");
  await page.getByRole("button", { name: "Créer un compte" }).click();
  await expect(page.getByRole("heading", { name: "Bonjour Awa" })).toBeVisible();

  await page.getByRole("link", { name: "Agenda", exact: true }).click();
  await expect(page.getByText("Aucun agenda connecté.")).toBeVisible();
  await page.getByRole("link", { name: "Connecter un compte" }).click();
  await expect(page.getByText("Non connecté")).toBeVisible();

  let target: URL | null = null;
  await page.route("https://accounts.google.com/**", (route) => {
    target = new URL(route.request().url());
    return route.fulfill({ body: "Google" });
  });
  await page.getByRole("button", { name: "Connecter Google" }).click();
  await expect.poll(() => target?.searchParams.get("redirect_uri")).toBe("http://localhost:3000/connexions/google/retour");
  expect(target!.searchParams.get("scope")).toContain("gmail.readonly");

  // Refus chez Google, puis demande forgée
  await page.goto("/connexions/google/retour?error=access_denied");
  await expect(page.getByRole("alert").first()).toContainText("annulé la connexion");
  await page.goto("/connexions/google/retour?code=x&state=faux");
  await expect(page.getByRole("alert").first()).toContainText("a expiré");

  // Jeton d'accès expiré : la session est renouvelée et la page demandée s'affiche.
  await context.clearCookies({ name: "aion_at" });
  await page.goto("/connexions");
  await expect(page).toHaveURL("http://localhost:3000/connexions");
  await expect(page.getByRole("heading", { name: "Connexions" })).toBeVisible();
  // La redirection est relative, donc juste aussi derrière l'adresse d'un hébergeur
  const r = await page.request.get("/session/refresh?next=/agenda", { maxRedirects: 0 });
  expect(r.headers()["location"]).toBe("/agenda");
});
