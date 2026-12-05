"""Vérification des jetons d'identité Google et Apple (OpenID Connect).

Les applications Web et mobile obtiennent un `id_token` auprès du fournisseur (Google Sign-In,
Sign in with Apple) et l'envoient au backend, qui vérifie ici la signature (clés publiques JWKS
du fournisseur), l'émetteur, l'audience, l'expiration et le nonce.
"""

import time
from dataclasses import dataclass

import httpx
import jwt

from app.core.config import get_settings
from app.core.errors import AppError


class OidcInvalid(AppError):
    status, code, title = 401, "oidc_invalid", "Connexion externe refusée"


@dataclass(frozen=True)
class ProviderConfig:
    issuers: tuple[str, ...]
    jwks_url: str


PROVIDERS = {
    "google": ProviderConfig(
        ("https://accounts.google.com", "accounts.google.com"),
        "https://www.googleapis.com/oauth2/v3/certs",
    ),
    "apple": ProviderConfig(("https://appleid.apple.com",), "https://appleid.apple.com/auth/keys"),
}


@dataclass(frozen=True)
class ExternalIdentity:
    provider: str
    subject: str
    email: str | None
    email_verified: bool
    name: str | None


_jwks_cache: dict[str, tuple[float, dict]] = {}
_JWKS_TTL = 3600


async def fetch_jwks(url: str) -> dict:
    cached = _jwks_cache.get(url)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(url)
        response.raise_for_status()
        keys = response.json()
    _jwks_cache[url] = (time.monotonic() + _JWKS_TTL, keys)
    return keys


def _audiences(provider: str) -> list[str]:
    s = get_settings()
    raw = s.google_client_ids if provider == "google" else s.apple_client_ids
    return s._split(raw)


async def verify_id_token(provider: str, id_token: str, nonce: str | None) -> ExternalIdentity:
    config = PROVIDERS.get(provider)
    if config is None:
        raise OidcInvalid("Fournisseur non pris en charge")
    audiences = _audiences(provider)
    if not audiences:
        raise OidcInvalid(f"La connexion {provider} n'est pas encore configurée")
    try:
        kid = jwt.get_unverified_header(id_token).get("kid")
        jwks = await fetch_jwks(config.jwks_url)
        key_data = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
        if key_data is None:
            raise OidcInvalid("Clé de signature inconnue")
        key = jwt.PyJWK(key_data).key
        claims = jwt.decode(
            id_token,
            key,
            algorithms=["RS256"],
            audience=audiences,
            issuer=list(config.issuers),
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except OidcInvalid:
        raise
    except (jwt.PyJWTError, httpx.HTTPError, ValueError) as exc:
        raise OidcInvalid("Jeton d'identité invalide") from exc
    if nonce is not None and claims.get("nonce") != nonce:
        raise OidcInvalid("Nonce invalide")
    verified = claims.get("email_verified")
    return ExternalIdentity(
        provider=provider,
        subject=str(claims["sub"]),
        email=claims.get("email"),
        email_verified=verified is True or verified == "true",
        name=claims.get("name"),
    )
