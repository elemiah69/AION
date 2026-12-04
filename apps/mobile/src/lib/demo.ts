/*
 * Aperçu de démonstration (EXPO_PUBLIC_DEMO=1) : une fausse API en mémoire remplace le serveur,
 * pour essayer les écrans dans un navigateur sans backend. Elle reproduit les règles de l'API
 * réelle (mot de passe de 12 caractères, doublons, erreurs) mais ne contient aucune donnée :
 * seuls les comptes créés dans la page existent, et ils disparaissent au rechargement.
 * Elle n'est jamais incluse dans les builds normales.
 */

export const DEMO = process.env.EXPO_PUBLIC_DEMO === "1";

interface DemoUser {
  id: string;
  email: string;
  password: string;
  display_name: string;
  timezone: string;
}

const users = new Map<string, DemoUser>();
const tokens = new Map<string, string>(); // jeton -> id utilisateur

const id = () => Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2);
const tz = () => {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
};

function json(status: number, body?: unknown) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": status >= 400 ? "application/problem+json" : "application/json" },
  });
}
const problem = (status: number, code: string) => json(status, { status, code, title: code, detail: "" });

function pair(userId: string) {
  const access = id();
  const refresh = id() + id();
  tokens.set(access, userId);
  tokens.set(refresh, userId);
  return json(200, { access_token: access, refresh_token: refresh, token_type: "bearer", expires_in: 900 });
}

function me(u: DemoUser) {
  return {
    id: u.id,
    email: u.email,
    display_name: u.display_name,
    locale: "fr",
    timezone: u.timezone,
    persona: null,
    preferences: {},
    mfa_enabled: false,
    organization: { id: u.id, name: u.display_name, type: "personal", role: "owner" },
  };
}

export async function demoFetch(request: Request): Promise<Response> {
  const path = new URL(request.url).pathname.replace("/api/v1", "");
  const body = request.method === "GET" ? {} : await request.json().catch(() => ({}));
  const bearer = request.headers.get("Authorization")?.replace("Bearer ", "") ?? "";
  const current = users.get(tokens.get(bearer) ?? "");
  await new Promise((r) => setTimeout(r, 250)); // délai réseau simulé

  switch (`${request.method} ${path}`) {
    case "POST /auth/signup": {
      const email = String(body.email ?? "").toLowerCase();
      if (!email.includes("@") || String(body.password ?? "").length < 12 || !body.display_name)
        return problem(422, "validation_error");
      if ([...users.values()].some((u) => u.email === email)) return problem(409, "conflict");
      const u = { id: id(), email, password: body.password, display_name: body.display_name, timezone: tz() };
      users.set(u.id, u);
      return pair(u.id);
    }
    case "POST /auth/login": {
      const u = [...users.values()].find((x) => x.email === String(body.email ?? "").toLowerCase());
      return u && u.password === body.password ? pair(u.id) : problem(401, "invalid_credentials");
    }
    case "POST /auth/refresh": {
      const userId = tokens.get(body.refresh_token);
      if (!userId) return problem(401, "unauthorized");
      tokens.delete(body.refresh_token);
      return pair(userId);
    }
    case "POST /auth/password/forgot":
      return json(202, { detail: "ok" });
    case "POST /auth/logout":
      tokens.delete(bearer);
      return json(204);
    case "GET /me":
      return current ? json(200, me(current)) : problem(401, "unauthorized");
    case "PATCH /me":
      if (!current) return problem(401, "unauthorized");
      if (body.display_name) current.display_name = body.display_name;
      return json(200, me(current));
    default:
      return problem(404, "not_found");
  }
}
