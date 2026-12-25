"""Mots de passe (Argon2id), jetons d'accès (JWT), jetons de rafraîchissement opaques, TOTP."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings
from app.core.errors import NotAuthenticated

_hasher = PasswordHasher()  # paramètres Argon2id par défaut recommandés par la bibliothèque
# Hash factice pour garder un temps de réponse constant quand l'e-mail n'existe pas
_DUMMY_HASH = _hasher.hash("aion-dummy-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, InvalidHashError):
        return False


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _encode(claims: dict[str, Any], ttl_seconds: int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {**claims, "iat": now, "exp": now + timedelta(seconds=ttl_seconds)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: UUID, org_id: UUID, role: str, session_id: UUID) -> str:
    return _encode(
        {
            "typ": "access",
            "sub": str(user_id),
            "org": str(org_id),
            "role": role,
            "sid": str(session_id),
        },
        get_settings().access_token_ttl_seconds,
    )


def create_mfa_challenge(user_id: UUID) -> str:
    return _encode({"typ": "mfa", "sub": str(user_id)}, get_settings().mfa_challenge_ttl_seconds)


def create_oauth_state(user_id: UUID, org_id: UUID, nonce: str, ttl_seconds: int) -> str:
    """Paramètre `state` d'une connexion externe, lié à l'utilisateur qui l'a demandée."""
    return _encode(
        {"typ": "google_oauth", "sub": str(user_id), "org": str(org_id), "nonce": nonce},
        ttl_seconds,
    )


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise NotAuthenticated("Jeton invalide ou expiré") from exc
    if claims.get("typ") != expected_type:
        raise NotAuthenticated("Type de jeton invalide")
    return claims


def new_totp_secret() -> str:
    return pyotp.random_base32()


def totp_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="AION")


def verify_totp(secret: str, code: str) -> bool:
    return pyotp.TOTP(secret).verify(code, valid_window=1)
