"""Connexion, renouvellement et déconnexion du compte Google d'un utilisateur."""

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto, security
from app.core.config import get_settings
from app.core.errors import AppError, NotAuthenticated, NotFound
from app.db.session import _maker, set_tenant_context
from app.modules.auth.models import UserProfile
from app.modules.connectors import google
from app.modules.connectors.models import STATUS_ACTIVE, STATUS_EXPIRED, ConnectedAccount
from app.modules.organizations.keys import org_data_key

STATE_TTL_SECONDS = 600


class OAuthStateInvalid(AppError):
    status, code, title = 400, "oauth_state_invalid", "Demande de connexion invalide ou expirée"


class GoogleNoScope(AppError):
    status, code, title = 422, "google_no_scope", "Aucune autorisation accordée"


def _aad(account_user: UUID, kind: str) -> bytes:
    return f"connector:google:{account_user}:{kind}".encode()


def _verifier(nonce: str) -> str:
    """Vérificateur PKCE dérivé du nonce : rien de secret ne transite par le navigateur."""
    digest = hmac.new(
        get_settings().jwt_secret.encode(), f"google-pkce:{nonce}".encode(), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def start_google(user_id: UUID, org_id: UUID) -> str:
    if not google.configured():
        raise google.GoogleNotConfigured()
    nonce = secrets.token_urlsafe(24)
    state = security.create_oauth_state(user_id, org_id, nonce, STATE_TTL_SECONDS)
    challenge = hashlib.sha256(_verifier(nonce).encode()).digest()
    return google.authorization_url(state, base64.urlsafe_b64encode(challenge).decode().rstrip("="))


async def google_account(session: AsyncSession, user_id: UUID) -> ConnectedAccount | None:
    return await session.scalar(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == user_id, ConnectedAccount.provider == "google"
        )
    )


async def complete_google(
    session: AsyncSession, user_id: UUID, org_id: UUID, state: str, code: str
) -> ConnectedAccount:
    if not google.configured():
        raise google.GoogleNotConfigured()
    try:
        claims = security.decode_token(state, "google_oauth")
    except NotAuthenticated as exc:
        raise OAuthStateInvalid() from exc
    # La demande doit venir du même utilisateur : empêche de rattacher le compte d'un tiers
    if claims["sub"] != str(user_id) or claims["org"] != str(org_id):
        raise OAuthStateInvalid()
    tokens = await google.exchange_code(code, _verifier(claims["nonce"]))
    if not {google.SCOPE_CALENDAR, google.SCOPE_GMAIL} & set(tokens.scopes):
        raise GoogleNoScope()
    if not tokens.refresh_token:
        raise google.GoogleReconnect("Google n'a pas fourni d'accès durable")
    key = await org_data_key(session, org_id)
    account = await google_account(session, user_id)
    if account is None:
        account = ConnectedAccount(organization_id=org_id, user_id=user_id, provider="google")
        session.add(account)
    account.account_email = tokens.email
    account.scopes = " ".join(tokens.scopes)
    account.status = STATUS_ACTIVE
    account.refresh_token_encrypted = crypto.encrypt_with(
        key, tokens.refresh_token, _aad(user_id, "refresh")
    )
    _store_access(account, key, tokens)
    await session.flush()
    return account


def _store_access(account: ConnectedAccount, key: bytes, tokens: google.Tokens) -> None:
    now = datetime.now(UTC)
    account.access_token_encrypted = crypto.encrypt_with(
        key, tokens.access_token, _aad(account.user_id, "access")
    )
    account.access_token_expires_at = now + timedelta(seconds=tokens.expires_in)
    account.updated_at = now


async def disconnect_google(session: AsyncSession, user_id: UUID, org_id: UUID) -> bool:
    """Efface les jetons ; renvoie vrai si Google a confirmé le retrait de l'accès."""
    account = await google_account(session, user_id)
    if account is None:
        raise NotFound("Aucun compte Google connecté")
    key = await org_data_key(session, org_id)
    token = crypto.decrypt_with(key, account.refresh_token_encrypted, _aad(user_id, "refresh"))
    await session.delete(account)
    await session.flush()
    return await google.revoke(token)


async def google_token(user_id: UUID, org_id: UUID, scope: str) -> str:
    """Jeton d'accès valide, renouvelé si besoin. Utilise sa propre transaction : les agents
    l'appellent pendant le flux de réponse, après la fin de la requête."""
    async with _maker()() as session:
        await set_tenant_context(session, user_id, org_id)
        account = await google_account(session, user_id)
        if account is None:
            raise google.GoogleNotConnected()
        if account.status != STATUS_ACTIVE or scope not in account.scopes.split():
            raise google.GoogleReconnect()
        key = await org_data_key(session, org_id)
        if account.access_token_expires_at > datetime.now(UTC) + timedelta(minutes=1):
            token = crypto.decrypt_with(
                key, account.access_token_encrypted, _aad(user_id, "access")
            )
            await session.commit()
            return token
        stored = crypto.decrypt_with(key, account.refresh_token_encrypted, _aad(user_id, "refresh"))
        await session.commit()  # aucun verrou gardé pendant l'appel à Google
    try:
        tokens = await google.refresh(stored)
    except google.GoogleReconnect:
        await mark_expired(user_id, org_id)
        raise
    async with _maker()() as session:
        await set_tenant_context(session, user_id, org_id)
        account = await google_account(session, user_id)
        if account is None:  # déconnecté entre-temps : le jeton n'est ni gardé ni utilisé
            raise google.GoogleNotConnected()
        _store_access(account, key, tokens)
        await session.commit()
    return tokens.access_token


async def mark_expired(user_id: UUID, org_id: UUID) -> None:
    async with _maker()() as session:
        await set_tenant_context(session, user_id, org_id)
        account = await google_account(session, user_id)
        if account is not None:
            account.status = STATUS_EXPIRED
        await session.commit()


async def user_zone(session: AsyncSession, user_id: UUID) -> ZoneInfo:
    name = await session.scalar(select(UserProfile.timezone).where(UserProfile.user_id == user_id))
    return ZoneInfo(name or "UTC")
