import * as SecureStore from "expo-secure-store";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { createApiClient, isMfaChallenge, toProblem, type Me, type MfaChallenge, type TokenPair } from "@aion/api-client";

/*
 * Session mobile : les jetons sont gardés dans le trousseau du téléphone (Keychain iOS,
 * Keystore Android) via expo-secure-store, jamais dans un stockage en clair.
 */

const API_URL = process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8000";
const KEY = "aion.session";

interface Stored {
  access: string;
  refresh: string;
  expiresAt: number;
}

type Status = "loading" | "signedOut" | "signedIn";
export type AuthResult = { ok: true } | { ok: false; code: string } | { ok: false; mfaToken: string; code: "mfa" };

const publicApi = createApiClient({ baseUrl: API_URL });

async function save(tokens: TokenPair): Promise<Stored> {
  const s = { access: tokens.access_token, refresh: tokens.refresh_token, expiresAt: Date.now() + (tokens.expires_in - 30) * 1000 };
  await SecureStore.setItemAsync(KEY, JSON.stringify(s));
  return s;
}

function useSessionState() {
  const [status, setStatus] = useState<Status>("loading");
  const [me, setMe] = useState<Me | null>(null);
  const stored = useRef<Stored | null>(null);
  const refreshing = useRef<Promise<string | null> | null>(null);

  const signOutLocal = useCallback(async () => {
    stored.current = null;
    await SecureStore.deleteItemAsync(KEY);
    setMe(null);
    setStatus("signedOut");
  }, []);

  /** Jeton d'accès valide, renouvelé si besoin (un seul renouvellement à la fois). */
  const accessToken = useCallback(async (): Promise<string | null> => {
    const s = stored.current;
    if (!s) return null;
    if (s.expiresAt > Date.now()) return s.access;
    refreshing.current ??= (async () => {
      try {
        const { data } = await publicApi.POST("/api/v1/auth/refresh", { body: { refresh_token: s.refresh } });
        if (!data) {
          await signOutLocal();
          return null;
        }
        stored.current = await save(data);
        return stored.current.access;
      } catch {
        return null; // hors ligne : on garde la session, on réessaiera
      } finally {
        refreshing.current = null;
      }
    })();
    return refreshing.current;
  }, [signOutLocal]);

  const api = useMemo(() => createApiClient({ baseUrl: API_URL, getAccessToken: accessToken }), [accessToken]);

  const loadMe = useCallback(async () => {
    const { data, response } = await api.GET("/api/v1/me");
    if (data) {
      setMe(data);
      setStatus("signedIn");
    } else if (response.status === 401) {
      await signOutLocal();
    }
    return data ?? null;
  }, [api, signOutLocal]);

  useEffect(() => {
    (async () => {
      const raw = await SecureStore.getItemAsync(KEY);
      if (!raw) return setStatus("signedOut");
      stored.current = JSON.parse(raw) as Stored;
      try {
        if (!(await loadMe())) setStatus((s) => (s === "loading" ? "signedOut" : s));
      } catch {
        setStatus("signedOut");
      }
    })();
  }, [loadMe]);

  const finish = useCallback(
    async (body: TokenPair | MfaChallenge): Promise<AuthResult> => {
      if (isMfaChallenge(body)) return { ok: false, code: "mfa", mfaToken: body.mfa_token };
      stored.current = await save(body);
      await loadMe();
      return { ok: true };
    },
    [loadMe],
  );

  const run = useCallback(
    async (fn: () => Promise<{ data?: TokenPair | MfaChallenge; error?: unknown; response: Response }>): Promise<AuthResult> => {
      try {
        const { data, error, response } = await fn();
        if (data) return finish(data);
        return { ok: false, code: toProblem(error, response.status).code };
      } catch {
        return { ok: false, code: "network" };
      }
    },
    [finish],
  );

  return {
    status,
    me,
    api,
    reloadMe: loadMe,
    login: (email: string, password: string) =>
      run(() => publicApi.POST("/api/v1/auth/login", { body: { email, password } })),
    signup: (email: string, password: string, display_name: string) =>
      run(() => publicApi.POST("/api/v1/auth/signup", { body: { email, password, display_name } })),
    verifyMfa: (mfa_token: string, code: string) =>
      run(() => publicApi.POST("/api/v1/auth/mfa/verify", { body: { mfa_token, code } })),
    forgot: async (email: string) => {
      try {
        const { response } = await publicApi.POST("/api/v1/auth/password/forgot", { body: { email } });
        return response.status === 202 ? null : response.status === 429 ? "too_many_requests" : "generic";
      } catch {
        return "network";
      }
    },
    logout: async () => {
      try {
        await api.POST("/api/v1/auth/logout");
      } catch {
        // déconnexion locale même hors ligne
      }
      await signOutLocal();
    },
  };
}

type Session = ReturnType<typeof useSessionState>;
const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const value = useSessionState();
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession hors de SessionProvider");
  return ctx;
}
