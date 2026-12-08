/*
 * Aperçu de démonstration (EXPO_PUBLIC_DEMO=1) : une fausse API en mémoire remplace le serveur,
 * pour essayer les écrans dans un navigateur sans backend. Elle reproduit les règles de l'API
 * réelle (mot de passe de 12 caractères, doublons, erreurs) mais ne contient aucune donnée :
 * seuls les comptes créés dans la page existent, et ils disparaissent au rechargement.
 * Elle n'est jamais incluse dans les builds normales.
 */

import TEMPLATES from "@aion/api-client/agent-templates.json";

export const DEMO = process.env.EXPO_PUBLIC_DEMO === "1";

/** Message de l'aperçu : aucune IA n'y est appelée, aucune réponse n'est inventée. */
export const DEMO_CHAT_NOTICE =
  "Aperçu de démonstration : aucun modèle d'IA n'est appelé ici. Pour discuter vraiment avec un agent, l'application doit être reliée au serveur AION.";

interface DemoUser {
  id: string;
  email: string;
  password: string;
  display_name: string;
  timezone: string;
}

interface DemoAgent {
  id: string;
  template_code: string | null;
  name: string;
  avatar: string;
  description: string;
  domain: string;
  instructions: string;
  instructions_version: number;
  model_id: string | null;
  autonomy_level: number;
  monthly_budget_usd: number | null;
  month_spent_usd: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

interface DemoConversation {
  id: string;
  title: string;
  agent_id: string | null;
  created_at: string;
  updated_at: string;
  messages: { id: string; role: "user" | "assistant"; content: string; agent: unknown; model: null; cost_usd: 0; status: "ok" | "error"; error_code: string | null; created_at: string }[];
}

const users = new Map<string, DemoUser>();
const agentsByUser = new Map<string, DemoAgent[]>();
const convsByUser = new Map<string, DemoConversation[]>();
const now = () => new Date().toISOString();

function demoAgents(userId: string): DemoAgent[] {
  if (!agentsByUser.has(userId)) {
    agentsByUser.set(
      userId,
      TEMPLATES.map((t) => ({
        id: id(),
        template_code: t.code,
        name: t.name,
        avatar: t.avatar,
        description: t.description,
        domain: t.domain,
        instructions: t.instructions,
        instructions_version: 1,
        model_id: null,
        autonomy_level: t.autonomy_level,
        monthly_budget_usd: null,
        month_spent_usd: 0,
        is_active: true,
        created_at: now(),
        updated_at: now(),
      })),
    );
  }
  return agentsByUser.get(userId)!;
}

function convOut(c: DemoConversation, agents: DemoAgent[]) {
  const a = agents.find((x) => x.id === c.agent_id);
  return { id: c.id, title: c.title, agent: a ? { id: a.id, name: a.name, avatar: a.avatar } : null, archived: false, created_at: c.created_at, updated_at: c.updated_at };
}

function demoAgentsRoute(method: string, path: string, body: Record<string, unknown>, u: DemoUser): Response | null {
  const agents = demoAgents(u.id);
  const convs = convsByUser.get(u.id) ?? (convsByUser.set(u.id, []), convsByUser.get(u.id)!);
  if (method === "GET" && path === "/agents") return json(200, agents);
  if (method === "GET" && path === "/ai/models") return json(200, []);
  if (method === "POST" && path === "/agents/draft") return problem(502, "demo_mode");
  if (method === "POST" && path === "/agents") {
    if (!body.name || !body.instructions) return problem(422, "validation_error");
    const a: DemoAgent = { ...agents[0]!, ...(body as Partial<DemoAgent>), id: id(), template_code: null, instructions_version: 1, month_spent_usd: 0, is_active: true, created_at: now(), updated_at: now() };
    agents.push(a);
    return json(201, a);
  }
  const agentMatch = path.match(/^\/agents\/([^/]+)$/);
  if (agentMatch) {
    const a = agents.find((x) => x.id === agentMatch[1]);
    if (!a) return problem(404, "not_found");
    if (method === "GET") return json(200, a);
    if (method === "DELETE") {
      agents.splice(agents.indexOf(a), 1);
      return json(204);
    }
    if (method === "PATCH") {
      const { instructions, clear_budget: _c, ...rest } = body as Partial<DemoAgent> & { clear_budget?: boolean };
      Object.assign(a, Object.fromEntries(Object.entries(rest).filter(([, v]) => v !== undefined && v !== null)), { updated_at: now() });
      if (instructions && instructions !== a.instructions) {
        a.instructions = instructions;
        a.instructions_version += 1;
      }
      return json(200, a);
    }
  }
  if (method === "GET" && path === "/conversations") return json(200, [...convs].reverse().map((c) => convOut(c, agents)));
  if (method === "POST" && path === "/conversations") {
    const c: DemoConversation = { id: id(), title: "Nouvelle conversation", agent_id: (body.agent_id as string) ?? null, created_at: now(), updated_at: now(), messages: [] };
    convs.push(c);
    return json(201, convOut(c, agents));
  }
  const convMatch = path.match(/^\/conversations\/([^/]+)(\/messages)?$/);
  if (convMatch) {
    const c = convs.find((x) => x.id === convMatch[1]);
    if (!c) return problem(404, "not_found");
    if (convMatch[2] && method === "POST") {
      const content = String(body.content ?? "").trim();
      if (c.title === "Nouvelle conversation") c.title = content.slice(0, 60);
      c.messages.push({ id: id(), role: "user", content, agent: null, model: null, cost_usd: 0, status: "ok", error_code: null, created_at: now() });
      const a = agents.find((x) => x.id === c.agent_id) ?? agents[0]!;
      const agent = { id: a.id, name: a.name, avatar: a.avatar };
      c.messages.push({ id: id(), role: "assistant", content: DEMO_CHAT_NOTICE, agent, model: null, cost_usd: 0, status: "error", error_code: "demo_mode", created_at: now() });
      const sse =
        `event: agent\ndata: ${JSON.stringify({ ...agent, auto: !c.agent_id, reason: "demo" })}\n\n` +
        `event: error\ndata: ${JSON.stringify({ code: "demo_mode", message: DEMO_CHAT_NOTICE })}\n\n`;
      return new Response(sse, { status: 200, headers: { "Content-Type": "text/event-stream" } });
    }
    if (method === "GET") return json(200, { ...convOut(c, agents), messages: c.messages });
    if (method === "DELETE") {
      convs.splice(convs.indexOf(c), 1);
      return json(204);
    }
    if (method === "PATCH") {
      if ("agent_id" in body || body.auto_agent) c.agent_id = body.auto_agent ? null : ((body.agent_id as string) ?? null);
      return json(200, convOut(c, agents));
    }
  }
  return null;
}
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
    default: {
      if (!current) return problem(401, "unauthorized");
      return demoAgentsRoute(request.method, path, body, current) ?? problem(404, "not_found");
    }
  }
}
