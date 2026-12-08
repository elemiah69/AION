"""Logique d'authentification : inscription, connexion, MFA, rafraîchissement, déconnexion."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from uuid_utils.compat import uuid7

from app.core import crypto
from app.core.config import get_settings
from app.core.errors import AppError, Conflict, InvalidCredentials, NotAuthenticated
from app.core.mailer import send_email
from app.core.security import (
    create_access_token,
    create_mfa_challenge,
    decode_token,
    hash_password,
    hash_token,
    new_refresh_token,
    new_totp_secret,
    totp_uri,
    verify_password,
    verify_totp,
)
from app.db.session import set_tenant_context
from app.modules.audit import service as audit
from app.modules.auth.models import (
    AuthIdentity,
    MfaFactor,
    PasswordResetToken,
    Session,
    User,
    UserProfile,
)
from app.modules.auth.oidc import ExternalIdentity, OidcInvalid
from app.modules.auth.schemas import MfaChallenge, TokenPair
from app.modules.organizations.models import ROLE_ORG_ADMIN, Organization, OrganizationMember


class SignupClosed(AppError):
    status, code, title = 403, "signup_closed", "Inscriptions fermées"


class MfaInvalid(AppError):
    status, code, title = 401, "mfa_invalid", "Code de vérification invalide"


def _now() -> datetime:
    return datetime.now(UTC)


async def _membership(session: AsyncSession, user_id: UUID) -> OrganizationMember:
    """Organisation par défaut : l'organisation personnelle (première adhésion)."""
    member = await session.scalar(
        select(OrganizationMember)
        .where(OrganizationMember.user_id == user_id)
        .order_by(OrganizationMember.created_at, OrganizationMember.id)
        .limit(1)
    )
    if member is None:
        raise InvalidCredentials()
    return member


async def _open_session(
    session: AsyncSession,
    user_id: UUID,
    member: OrganizationMember,
    device: str | None,
    ip: str | None,
) -> TokenPair:
    settings = get_settings()
    refresh = new_refresh_token()
    login = Session(
        id=uuid7(),
        user_id=user_id,
        organization_id=member.organization_id,
        refresh_token_hash=hash_token(refresh),
        device=device,
        ip=ip,
        expires_at=_now() + timedelta(days=settings.refresh_token_ttl_days),
    )
    session.add(login)
    await session.flush()
    access = create_access_token(user_id, member.organization_id, member.role, login.id)
    return TokenPair(
        access_token=access, refresh_token=refresh, expires_in=settings.access_token_ttl_seconds
    )


async def _create_account(
    session: AsyncSession,
    email: str,
    password_hash: str | None,
    display_name: str,
    ip: str | None,
    email_verified: bool = False,
) -> tuple[UUID, OrganizationMember]:
    """Crée l'utilisateur, son profil et son organisation personnelle (rôle administrateur)."""
    allowed = get_settings().signup_allowed_email_set
    if allowed and email.strip().lower() not in allowed:
        raise SignupClosed("Instance réservée : cette adresse ne peut pas créer de compte")
    user_id, org_id = uuid7(), uuid7()
    await set_tenant_context(session, user_id, org_id)
    try:
        async with session.begin_nested():
            session.add(
                User(
                    id=user_id,
                    email=email,
                    password_hash=password_hash,
                    email_verified_at=_now() if email_verified else None,
                )
            )
            await session.flush()
    except IntegrityError as exc:
        raise Conflict("Un compte existe déjà avec cette adresse e-mail") from exc
    session.add(UserProfile(user_id=user_id, display_name=display_name))
    session.add(Organization(id=org_id, name=display_name, type="personal"))
    await session.flush()
    member = OrganizationMember(organization_id=org_id, user_id=user_id, role=ROLE_ORG_ADMIN)
    session.add(member)
    await session.flush()
    await audit.record(
        session, organization_id=org_id, actor_id=user_id, action="auth.signup", ip=ip
    )
    return user_id, member


async def signup(
    session: AsyncSession,
    email: str,
    password: str,
    display_name: str,
    device: str | None = None,
    ip: str | None = None,
) -> TokenPair:
    user_id, member = await _create_account(
        session, email, hash_password(password), display_name, ip
    )
    return await _open_session(session, user_id, member, device, ip)


async def login(
    session: AsyncSession,
    email: str,
    password: str,
    device: str | None = None,
    ip: str | None = None,
) -> TokenPair | MfaChallenge:
    row = (
        await session.execute(
            text("SELECT id, password_hash, status FROM auth_find_user(:e)"), {"e": email}
        )
    ).first()
    if not verify_password(password, row.password_hash if row else None):
        raise InvalidCredentials()
    if row.status != "active":
        raise InvalidCredentials("Ce compte n'est pas actif")
    user_id: UUID = row.id
    await set_tenant_context(session, user_id, None)
    if await _mfa_factor(session, user_id, confirmed=True):
        return MfaChallenge(mfa_token=create_mfa_challenge(user_id))
    return await _complete_login(session, user_id, device, ip)


async def _complete_login(
    session: AsyncSession, user_id: UUID, device: str | None, ip: str | None
) -> TokenPair:
    member = await _membership(session, user_id)
    await set_tenant_context(session, user_id, member.organization_id)
    await audit.record(
        session,
        organization_id=member.organization_id,
        actor_id=user_id,
        action="auth.login",
        ip=ip,
    )
    return await _open_session(session, user_id, member, device, ip)


async def verify_mfa_login(
    session: AsyncSession,
    mfa_token: str,
    code: str,
    device: str | None = None,
    ip: str | None = None,
) -> TokenPair:
    user_id = UUID(decode_token(mfa_token, "mfa")["sub"])
    await set_tenant_context(session, user_id, None)
    factor = await _mfa_factor(session, user_id, confirmed=True)
    if factor is None or not verify_totp(crypto.decrypt(factor.secret_encrypted), code):
        raise MfaInvalid()
    return await _complete_login(session, user_id, device, ip)


async def refresh(session: AsyncSession, refresh_token: str) -> TokenPair:
    token_hash = hash_token(refresh_token)
    row = (
        await session.execute(text("SELECT * FROM auth_find_session(:h)"), {"h": token_hash})
    ).first()
    if row is None or row.revoked_at is not None or row.expires_at <= _now():
        raise NotAuthenticated("Session expirée")
    await set_tenant_context(session, row.user_id, row.organization_id)
    if row.is_previous:
        # Un ancien jeton est réutilisé : il a probablement été volé. On coupe la session.
        await session.execute(update(Session).where(Session.id == row.id).values(revoked_at=_now()))
        await audit.record(
            session,
            organization_id=row.organization_id,
            actor_id=row.user_id,
            action="auth.refresh_reuse_detected",
            target=str(row.id),
        )
        await session.commit()  # la révocation doit survivre à l'erreur renvoyée
        raise NotAuthenticated("Session révoquée")
    member = await session.scalar(
        select(OrganizationMember).where(
            OrganizationMember.user_id == row.user_id,
            OrganizationMember.organization_id == row.organization_id,
        )
    )
    if member is None:
        raise NotAuthenticated("Accès à l'organisation retiré")
    new_token = new_refresh_token()
    # La condition sur le hash courant empêche deux rafraîchissements concurrents
    result = await session.execute(
        update(Session)
        .where(Session.id == row.id, Session.refresh_token_hash == token_hash)
        .values(refresh_token_hash=hash_token(new_token), previous_token_hash=token_hash)
    )
    if result.rowcount != 1:
        raise NotAuthenticated("Session expirée")
    settings = get_settings()
    return TokenPair(
        access_token=create_access_token(row.user_id, row.organization_id, member.role, row.id),
        refresh_token=new_token,
        expires_in=settings.access_token_ttl_seconds,
    )


async def logout(session: AsyncSession, session_id: UUID, user_id: UUID, org_id: UUID) -> None:
    await session.execute(
        update(Session)
        .where(Session.id == session_id, Session.revoked_at.is_(None))
        .values(revoked_at=_now())
    )
    await audit.record(session, organization_id=org_id, actor_id=user_id, action="auth.logout")


async def _mfa_factor(session: AsyncSession, user_id: UUID, confirmed: bool) -> MfaFactor | None:
    query = select(MfaFactor).where(MfaFactor.user_id == user_id)
    query = query.where(
        MfaFactor.confirmed_at.is_not(None) if confirmed else MfaFactor.confirmed_at.is_(None)
    )
    return await session.scalar(query.order_by(MfaFactor.created_at.desc()).limit(1))


async def start_mfa_setup(session: AsyncSession, user_id: UUID) -> tuple[str, str]:
    if await _mfa_factor(session, user_id, confirmed=True):
        raise Conflict("La double authentification est déjà active")
    email = await session.scalar(select(User.email).where(User.id == user_id))
    secret = new_totp_secret()
    session.add(MfaFactor(user_id=user_id, secret_encrypted=crypto.encrypt(secret)))
    await session.flush()
    return secret, totp_uri(secret, email or "")


async def confirm_mfa(session: AsyncSession, user_id: UUID, org_id: UUID, code: str) -> None:
    factor = await _mfa_factor(session, user_id, confirmed=False)
    if factor is None or not verify_totp(crypto.decrypt(factor.secret_encrypted), code):
        raise MfaInvalid()
    factor.confirmed_at = _now()
    await audit.record(session, organization_id=org_id, actor_id=user_id, action="auth.mfa_enabled")


# ---- Connexion Google et Apple ------------------------------------------------------------


async def oauth_login(
    session: AsyncSession,
    identity: ExternalIdentity,
    device: str | None = None,
    ip: str | None = None,
) -> TokenPair | MfaChallenge:
    """Connecte (ou inscrit) un utilisateur à partir d'une identité externe vérifiée.

    Un compte existant n'est relié par e-mail que si le fournisseur certifie l'adresse :
    sinon quelqu'un pourrait prendre le contrôle d'un compte avec une adresse non vérifiée.
    """
    user_id = await session.scalar(
        text("SELECT auth_find_identity(:p, :s)"),
        {"p": identity.provider, "s": identity.subject},
    )
    if user_id is None:
        if not identity.email or not identity.email_verified:
            raise OidcInvalid("Le fournisseur n'a pas confirmé l'adresse e-mail")
        row = (
            await session.execute(
                text("SELECT id, status FROM auth_find_user(:e)"), {"e": identity.email}
            )
        ).first()
        if row is not None:
            if row.status != "active":
                raise InvalidCredentials("Ce compte n'est pas actif")
            user_id = row.id
            await set_tenant_context(session, user_id, None)
        else:
            name = identity.name or identity.email.split("@")[0]
            user_id, _ = await _create_account(
                session, identity.email, None, name[:120], ip, email_verified=True
            )
        session.add(
            AuthIdentity(
                user_id=user_id, provider=identity.provider, provider_subject=identity.subject
            )
        )
        await session.flush()
    else:
        await set_tenant_context(session, user_id, None)
    if await _mfa_factor(session, user_id, confirmed=True):
        # La MFA reste exigée même via Google ou Apple
        return MfaChallenge(mfa_token=create_mfa_challenge(user_id))
    return await _complete_login(session, user_id, device, ip)


# ---- Mot de passe oublié ------------------------------------------------------------------


async def request_password_reset(session: AsyncSession, email: str, ip: str | None) -> None:
    """Envoie un lien si le compte existe. La réponse est identique dans tous les cas."""
    row = (
        await session.execute(text("SELECT id, status FROM auth_find_user(:e)"), {"e": email})
    ).first()
    if row is None or row.status != "active":
        return
    settings = get_settings()
    token = new_refresh_token()
    await set_tenant_context(session, row.id, None)
    session.add(
        PasswordResetToken(
            user_id=row.id,
            token_hash=hash_token(token),
            expires_at=_now() + timedelta(minutes=settings.password_reset_ttl_minutes),
        )
    )
    await session.flush()
    link = f"{settings.web_app_url}/reinitialiser-mot-de-passe?jeton={token}"
    await send_email(
        email,
        "Réinitialisation de ton mot de passe AION",
        "Bonjour,\n\nPour choisir un nouveau mot de passe, ouvre ce lien "
        f"(valable {settings.password_reset_ttl_minutes} minutes) :\n{link}\n\n"
        "Si tu n'es pas à l'origine de cette demande, ignore cet e-mail.",
    )


async def reset_password(session: AsyncSession, token: str, new_password: str) -> None:
    row = (
        await session.execute(
            text("SELECT * FROM auth_find_reset_token(:h)"), {"h": hash_token(token)}
        )
    ).first()
    if row is None or row.used_at is not None or row.expires_at <= _now():
        raise ResetTokenInvalid()
    await set_tenant_context(session, row.user_id, None)
    used = await session.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.id == row.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=_now())
    )
    if used.rowcount != 1:
        raise ResetTokenInvalid()
    await session.execute(
        update(User).where(User.id == row.user_id).values(password_hash=hash_password(new_password))
    )
    # Toutes les sessions ouvertes sont coupées : un éventuel intrus est déconnecté
    await session.execute(
        update(Session)
        .where(Session.user_id == row.user_id, Session.revoked_at.is_(None))
        .values(revoked_at=_now())
    )
    member = await _membership(session, row.user_id)
    await set_tenant_context(session, row.user_id, member.organization_id)
    await audit.record(
        session,
        organization_id=member.organization_id,
        actor_id=row.user_id,
        action="auth.password_reset",
    )


class ResetTokenInvalid(AppError):
    status, code, title = 400, "reset_token_invalid", "Lien invalide ou expiré"
