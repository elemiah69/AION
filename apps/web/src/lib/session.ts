import "server-only";
import { cookies } from "next/headers";
import type { TokenPair } from "@aion/api-client";

/**
 * Les jetons ne quittent jamais le serveur Next.js : ils sont stockés dans des cookies
 * httpOnly, illisibles par le JavaScript du navigateur.
 */
export const ACCESS_COOKIE = "aion_at";
export const REFRESH_COOKIE = "aion_rt";
export const MFA_COOKIE = "aion_mfa";

const REFRESH_MAX_AGE = 60 * 60 * 24 * 30;

function base() {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production",
    path: "/",
  };
}

type CookieStore = Awaited<ReturnType<typeof cookies>>;

export function writeTokens(store: CookieStore, tokens: TokenPair) {
  // Le cookie d'accès expire avec le jeton : son absence déclenche le renouvellement.
  store.set(ACCESS_COOKIE, tokens.access_token, { ...base(), maxAge: tokens.expires_in - 30 });
  store.set(REFRESH_COOKIE, tokens.refresh_token, { ...base(), maxAge: REFRESH_MAX_AGE });
  store.delete(MFA_COOKIE);
}

export function writeMfaToken(store: CookieStore, mfaToken: string) {
  store.set(MFA_COOKIE, mfaToken, { ...base(), maxAge: 5 * 60 });
}

export function clearSession(store: CookieStore) {
  for (const name of [ACCESS_COOKIE, REFRESH_COOKIE, MFA_COOKIE]) store.delete(name);
}
