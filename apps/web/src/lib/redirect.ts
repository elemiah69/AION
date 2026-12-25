import "server-only";

/**
 * Redirection interne par chemin relatif. Derrière un hébergeur, `request.url` contient l'adresse
 * d'écoute du conteneur (https://0.0.0.0:10000) : une adresse absolue construite à partir d'elle
 * enverrait le navigateur dans le vide.
 */
export function redirectTo(path: string) {
  return new Response(null, { status: 307, headers: { Location: path } });
}
