"use server";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { createApiClient, isMfaChallenge, toProblem, type MfaChallenge, type TokenPair } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { apiUrl, serverApi } from "@/lib/api";
import type { FormState } from "@/lib/form";
import { MFA_COOKIE, clearSession, writeMfaToken, writeTokens } from "@/lib/session";

/** Client public ; transmet l'agent utilisateur et l'IP d'origine pour la liste des sessions. */
async function publicApi() {
  const h = await headers();
  const client = createApiClient({ baseUrl: apiUrl() });
  client.use({
    onRequest({ request }) {
      const ua = h.get("user-agent");
      if (ua) request.headers.set("User-Agent", ua);
      return request;
    },
  });
  return client;
}

const text = (data: FormData, name: string) => String(data.get(name) ?? "").trim();

function fail(error: unknown, status: number, data?: FormData, keep: string[] = []): FormState {
  const values = Object.fromEntries(keep.map((k) => [k, data ? text(data, k) : ""]));
  return { error: errorMessage(toProblem(error, status).code), values };
}

async function finishLogin(body: TokenPair | MfaChallenge): Promise<never> {
  const store = await cookies();
  if (isMfaChallenge(body)) {
    writeMfaToken(store, body.mfa_token);
    redirect("/verification");
  }
  writeTokens(store, body);
  redirect("/");
}

async function call<T>(fn: () => Promise<{ data?: T; error?: unknown; response: Response }>) {
  try {
    return await fn();
  } catch {
    return { data: undefined, error: { code: "network" }, response: new Response(null, { status: 503 }) };
  }
}

export async function loginAction(_: FormState, data: FormData): Promise<FormState> {
  const api = await publicApi();
  const r = await call(() =>
    api.POST("/api/v1/auth/login", { body: { email: text(data, "email"), password: String(data.get("password") ?? "") } }),
  );
  if (!r.data) return fail(r.error, r.response.status, data, ["email"]);
  return finishLogin(r.data);
}

export async function signupAction(_: FormState, data: FormData): Promise<FormState> {
  const api = await publicApi();
  const r = await call(() =>
    api.POST("/api/v1/auth/signup", {
      body: {
        email: text(data, "email"),
        password: String(data.get("password") ?? ""),
        display_name: text(data, "display_name"),
      },
    }),
  );
  if (!r.data) return fail(r.error, r.response.status, data, ["email", "display_name"]);
  return finishLogin(r.data);
}

export async function mfaAction(_: FormState, data: FormData): Promise<FormState> {
  const store = await cookies();
  const mfaToken = store.get(MFA_COOKIE)?.value;
  if (!mfaToken) redirect("/connexion");
  const api = await publicApi();
  const r = await call(() =>
    api.POST("/api/v1/auth/mfa/verify", { body: { mfa_token: mfaToken, code: text(data, "code") } }),
  );
  if (!r.data) return fail(r.error, r.response.status);
  return finishLogin(r.data);
}

export async function oauthAction(provider: "google" | "apple", idToken: string): Promise<FormState> {
  const api = await publicApi();
  const r = await call(() =>
    api.POST("/api/v1/auth/oauth/{provider}", { params: { path: { provider } }, body: { id_token: idToken } }),
  );
  if (!r.data) return fail(r.error, r.response.status);
  return finishLogin(r.data);
}

export async function forgotAction(_: FormState, data: FormData): Promise<FormState> {
  const api = await publicApi();
  const r = await call(() => api.POST("/api/v1/auth/password/forgot", { body: { email: text(data, "email") } }));
  if (r.response.status !== 202) return fail(r.error, r.response.status, data, ["email"]);
  return { success: t("auth.forgotSent") };
}

export async function resetAction(_: FormState, data: FormData): Promise<FormState> {
  const api = await publicApi();
  const r = await call(() =>
    api.POST("/api/v1/auth/password/reset", {
      body: { token: text(data, "token"), password: String(data.get("password") ?? "") },
    }),
  );
  if (r.response.status !== 204) return fail(r.error, r.response.status);
  return { success: t("auth.resetDone") };
}

export async function logoutAction(): Promise<void> {
  const api = await serverApi();
  await call(() => api.POST("/api/v1/auth/logout"));
  clearSession(await cookies());
  redirect("/connexion");
}

export async function updateProfileAction(_: FormState, data: FormData): Promise<FormState> {
  const api = await serverApi();
  const r = await call(() =>
    api.PATCH("/api/v1/me", {
      body: { display_name: text(data, "display_name"), timezone: text(data, "timezone") },
    }),
  );
  if (r.response.status === 401) redirect("/session/refresh?next=/parametres");
  if (!r.data) return fail(r.error, r.response.status, data, ["display_name", "timezone"]);
  return { success: t("profile.saved"), values: { display_name: r.data.display_name, timezone: r.data.timezone } };
}

