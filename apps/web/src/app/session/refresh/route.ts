import { cookies } from "next/headers";
import { type NextRequest } from "next/server";
import { createApiClient, type TokenPair } from "@aion/api-client";
import { apiUrl } from "@/lib/api";
import { redirectTo } from "@/lib/redirect";
import { REFRESH_COOKIE, clearSession, writeTokens } from "@/lib/session";

/**
 * Une page qui se réveille envoie plusieurs requêtes à la fois (navigation et préchargements),
 * toutes avec le même jeton de rafraîchissement. L'API n'accepte ce jeton qu'une fois et révoque
 * la session s'il revient (détection de vol) : on ne l'envoie donc qu'une fois, et les requêtes
 * simultanées partagent la réponse pendant quelques secondes.
 */
const SHARED_MS = 10_000;
const renewals = new Map<string, Promise<TokenPair | null>>();

function renew(refreshToken: string): Promise<TokenPair | null> {
  const current = renewals.get(refreshToken);
  if (current) return current;
  const renewal = createApiClient({ baseUrl: apiUrl() })
    .POST("/api/v1/auth/refresh", { body: { refresh_token: refreshToken } })
    .then(({ data }) => data ?? null)
    .catch(() => null); // API injoignable : retour à la connexion
  renewals.set(refreshToken, renewal);
  void renewal.then(() => setTimeout(() => renewals.delete(refreshToken), SHARED_MS));
  return renewal;
}

/** Renouvelle la session à partir du cookie de rafraîchissement, puis revient à la page demandée. */
export async function GET(request: NextRequest) {
  const raw = request.nextUrl.searchParams.get("next") ?? "/";
  // Uniquement des chemins internes, jamais une URL externe.
  const next = /^\/(?![/\\])[^\r\n\t]*$/.test(raw) ? raw : "/";
  const store = await cookies();
  const refreshToken = store.get(REFRESH_COOKIE)?.value;
  const tokens = refreshToken ? await renew(refreshToken) : null;
  if (tokens) {
    writeTokens(store, tokens);
    return redirectTo(next);
  }
  clearSession(store);
  return redirectTo("/connexion");
}
