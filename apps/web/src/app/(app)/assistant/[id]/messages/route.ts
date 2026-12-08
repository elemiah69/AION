import { cookies } from "next/headers";
import { type NextRequest } from "next/server";
import { apiUrl } from "@/lib/api";
import { ACCESS_COOKIE } from "@/lib/session";

/**
 * Relais du flux de réponse (Server-Sent Events) : le navigateur n'a jamais le jeton d'accès,
 * qui reste dans un cookie httpOnly ; ce relais l'ajoute et retransmet le flux tel quel.
 */
export async function POST(request: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) return new Response(null, { status: 404 });
  const token = (await cookies()).get(ACCESS_COOKIE)?.value;
  if (!token) return Response.json({ code: "not_authenticated" }, { status: 401 });
  let upstream: Response;
  try {
    upstream = await fetch(`${apiUrl()}/api/v1/conversations/${id}/messages`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: await request.text(),
      signal: request.signal,
    });
  } catch {
    return Response.json({ code: "network" }, { status: 502 });
  }
  const type = upstream.headers.get("content-type") ?? "application/json";
  return new Response(upstream.body, {
    status: upstream.status,
    headers: { "Content-Type": type, "Cache-Control": "no-cache", "X-Accel-Buffering": "no" },
  });
}
