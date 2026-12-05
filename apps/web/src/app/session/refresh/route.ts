import { cookies } from "next/headers";
import { NextResponse, type NextRequest } from "next/server";
import { createApiClient } from "@aion/api-client";
import { apiUrl } from "@/lib/api";
import { REFRESH_COOKIE, clearSession, writeTokens } from "@/lib/session";

/** Renouvelle la session à partir du cookie de rafraîchissement, puis revient à la page demandée. */
export async function GET(request: NextRequest) {
  const raw = request.nextUrl.searchParams.get("next") ?? "/";
  // Uniquement des chemins internes, jamais une URL externe.
  const next = raw.startsWith("/") && !raw.startsWith("//") ? raw : "/";
  const store = await cookies();
  const refreshToken = store.get(REFRESH_COOKIE)?.value;
  if (refreshToken) {
    try {
      const api = createApiClient({ baseUrl: apiUrl() });
      const { data } = await api.POST("/api/v1/auth/refresh", { body: { refresh_token: refreshToken } });
      if (data) {
        writeTokens(store, data);
        return NextResponse.redirect(new URL(next, request.url));
      }
    } catch {
      // API injoignable : retour à la connexion
    }
  }
  clearSession(store);
  return NextResponse.redirect(new URL("/connexion", request.url));
}
