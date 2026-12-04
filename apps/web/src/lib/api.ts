import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { createApiClient, type Me } from "@aion/api-client";
import { ACCESS_COOKIE } from "./session";

export const apiUrl = () => process.env.AION_API_URL ?? "http://localhost:8000";

/** Client API côté serveur, authentifié par le cookie d'accès s'il existe. */
export async function serverApi() {
  const store = await cookies();
  return createApiClient({
    baseUrl: apiUrl(),
    getAccessToken: () => store.get(ACCESS_COOKIE)?.value ?? null,
  });
}

/** Profil courant ; redirige vers le renouvellement de session si le jeton est refusé. */
export async function requireMe(path: string): Promise<Me> {
  const api = await serverApi();
  let result;
  try {
    result = await api.GET("/api/v1/me");
  } catch {
    throw new Error("API injoignable");
  }
  if (result.response.status === 401) {
    redirect(`/session/refresh?next=${encodeURIComponent(path)}`);
  }
  if (!result.data) throw new Error(`Erreur API ${result.response.status}`);
  return result.data;
}
