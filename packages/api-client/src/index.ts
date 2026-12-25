/**
 * Client typé de l'API AION, généré depuis le schéma OpenAPI du backend.
 * Régénérer après chaque changement d'API : `pnpm api:generate` (voir README).
 */
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type { components, paths };
export type TokenPair = components["schemas"]["TokenPair"];
export type MfaChallenge = components["schemas"]["MfaChallenge"];
export type Me = components["schemas"]["MeOut"];

/** Corps d'erreur au format RFC 9457 renvoyé par l'API. */
export interface ApiProblem {
  status: number;
  code: string;
  title: string;
  detail: string;
}

export function isMfaChallenge(body: TokenPair | MfaChallenge): body is MfaChallenge {
  return "mfa_required" in body && body.mfa_required === true;
}

export interface ClientOptions {
  baseUrl: string;
  /** Renvoie le jeton d'accès courant (ou null si non connecté). */
  getAccessToken?: () => string | null | Promise<string | null>;
  /** Remplace fetch (tests, aperçu de démonstration sans serveur). */
  fetch?: (input: Request) => Promise<Response>;
}

export function createApiClient({ baseUrl, getAccessToken, fetch }: ClientOptions) {
  const client = createClient<paths>(fetch ? { baseUrl, fetch } : { baseUrl });
  if (getAccessToken) {
    client.use({
      async onRequest({ request }) {
        const token = await getAccessToken();
        if (token) request.headers.set("Authorization", `Bearer ${token}`);
        return request;
      },
    });
  }
  return client;
}

export type ApiClient = ReturnType<typeof createApiClient>;

export function toProblem(error: unknown, status: number): ApiProblem {
  const e = (error ?? {}) as Partial<ApiProblem>;
  return {
    status,
    code: e.code ?? (status === 0 ? "network" : "internal_error"),
    title: e.title ?? "Erreur",
    detail: e.detail ?? "",
  };
}

export { readSse, splitSse, type ChatEvent } from "./sse";
export type Agent = components["schemas"]["AgentOut"];
export type AgentDraft = components["schemas"]["AgentDraft"];
export type AgentTemplate = components["schemas"]["TemplateOut"];
export type Conversation = components["schemas"]["ConversationOut"];
export type ConversationDetail = components["schemas"]["ConversationDetail"];
export type ChatMessage = components["schemas"]["MessageOut"];
export type AiModel = components["schemas"]["ModelOut"];
export type GoogleConnection = components["schemas"]["GoogleConnectionOut"];
export type CalendarEvent = components["schemas"]["EventOut"];
