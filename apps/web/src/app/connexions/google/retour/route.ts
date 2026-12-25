import { type NextRequest } from "next/server";
import { toProblem } from "@aion/api-client";
import { serverApi } from "@/lib/api";
import { redirectTo } from "@/lib/redirect";

const failed = (code: string) => redirectTo(`/connexions?erreur=${encodeURIComponent(code)}`);

/** Retour de Google après l'autorisation : le code est échangé côté serveur, jamais affiché. */
export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const code = params.get("code");
  const state = params.get("state");
  if (params.get("error")) return failed(params.get("error") === "access_denied" ? "google_denied" : "google_unavailable");
  if (!code || !state) return failed("oauth_state_invalid");
  try {
    const api = await serverApi();
    const r = await api.POST("/api/v1/connections/google/callback", { body: { code, state } });
    if (r.data) return redirectTo("/connexions?connecte=1");
    if (r.response.status === 401) {
      return redirectTo(`/session/refresh?next=${encodeURIComponent(request.nextUrl.pathname + request.nextUrl.search)}`);
    }
    return failed(toProblem(r.error, r.response.status).code);
  } catch {
    return failed("network");
  }
}
