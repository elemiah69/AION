import { NextResponse, type NextRequest } from "next/server";

/** Pages accessibles sans session. */
const PUBLIC = ["/connexion", "/inscription", "/mot-de-passe-oublie", "/reinitialiser-mot-de-passe", "/verification", "/session/refresh"];

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (PUBLIC.some((p) => pathname === p || pathname.startsWith(`${p}/`))) return NextResponse.next();
  if (request.cookies.has("aion_at")) return NextResponse.next();
  const target = request.cookies.has("aion_rt")
    ? `/session/refresh?next=${encodeURIComponent(pathname + search)}`
    : "/connexion";
  return NextResponse.redirect(new URL(target, request.url));
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|ico|webmanifest)$).*)"],
};
