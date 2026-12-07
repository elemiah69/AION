"""Routes d'authentification et de profil courant."""

from typing import Annotated, Literal
from zoneinfo import available_timezones

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit
from app.core.errors import AppError, NotFound
from app.db.session import get_session
from app.modules.auth import oidc, service
from app.modules.auth.deps import CurrentPrincipal, TenantSession
from app.modules.auth.models import MfaFactor, User, UserProfile
from app.modules.auth.schemas import (
    LoginIn,
    MeOut,
    MfaChallenge,
    MfaConfirmIn,
    MfaSetupOut,
    MfaVerifyIn,
    OAuthIn,
    OrganizationOut,
    PasswordResetIn,
    PasswordResetRequestIn,
    ProfileUpdateIn,
    RefreshIn,
    SignupIn,
    TokenPair,
)
from app.modules.organizations.models import Organization

router = APIRouter(prefix="/api/v1", tags=["auth"])
# Validée avant l'envoi de la réponse : le jeton renvoyé est utilisable immédiatement.
PublicSession = Annotated[AsyncSession, Depends(get_session, scope="function")]

# Limites par fenêtre de 15 minutes
_WINDOW = 900


def _client(request: Request) -> tuple[str | None, str | None]:
    device = (request.headers.get("user-agent") or "")[:200] or None
    return device, request.client.host if request.client else None


async def _limit(request: Request, action: str, ip_limit: int, email: str | None = None) -> None:
    await ratelimit.hit(f"{action}:ip:{ratelimit.client_ip(request)}", ip_limit, _WINDOW)
    if email:
        await ratelimit.hit(f"{action}:email:{email.lower()}", 10, _WINDOW)


@router.post("/auth/signup", response_model=TokenPair, status_code=201)
async def signup(body: SignupIn, request: Request, session: PublicSession) -> TokenPair:
    await _limit(request, "signup", 20)
    device, ip = _client(request)
    return await service.signup(session, body.email, body.password, body.display_name, device, ip)


@router.post("/auth/login", response_model=TokenPair | MfaChallenge)
async def login(body: LoginIn, request: Request, session: PublicSession):
    await _limit(request, "login", 50, body.email)
    device, ip = _client(request)
    return await service.login(session, body.email, body.password, device, ip)


@router.post("/auth/oauth/{provider}", response_model=TokenPair | MfaChallenge)
async def oauth(
    provider: Literal["google", "apple"], body: OAuthIn, request: Request, session: PublicSession
):
    await _limit(request, "oauth", 50)
    identity = await oidc.verify_id_token(provider, body.id_token, body.nonce)
    device, ip = _client(request)
    return await service.oauth_login(session, identity, device, ip)


@router.post("/auth/mfa/verify", response_model=TokenPair)
async def mfa_verify(body: MfaVerifyIn, request: Request, session: PublicSession) -> TokenPair:
    await _limit(request, "mfa", 30)
    device, ip = _client(request)
    return await service.verify_mfa_login(session, body.mfa_token, body.code, device, ip)


@router.post("/auth/refresh", response_model=TokenPair)
async def refresh(body: RefreshIn, session: PublicSession) -> TokenPair:
    return await service.refresh(session, body.refresh_token)


@router.post("/auth/logout", status_code=204)
async def logout(principal: CurrentPrincipal, session: TenantSession) -> None:
    await service.logout(session, principal.session_id, principal.user_id, principal.org_id)


@router.post("/auth/password/forgot", status_code=202)
async def password_forgot(
    body: PasswordResetRequestIn, request: Request, session: PublicSession
) -> dict[str, str]:
    await _limit(request, "reset", 10, body.email)
    await service.request_password_reset(session, body.email, ratelimit.client_ip(request))
    return {"detail": "Si un compte existe pour cette adresse, un e-mail vient d'être envoyé."}


@router.post("/auth/password/reset", status_code=204)
async def password_reset(body: PasswordResetIn, request: Request, session: PublicSession) -> None:
    await _limit(request, "reset-confirm", 20)
    await service.reset_password(session, body.token, body.password)


@router.post("/auth/mfa/setup", response_model=MfaSetupOut)
async def mfa_setup(principal: CurrentPrincipal, session: TenantSession) -> MfaSetupOut:
    secret, uri = await service.start_mfa_setup(session, principal.user_id)
    return MfaSetupOut(secret=secret, otpauth_uri=uri)


@router.post("/auth/mfa/confirm", status_code=204)
async def mfa_confirm(
    body: MfaConfirmIn, principal: CurrentPrincipal, session: TenantSession
) -> None:
    await service.confirm_mfa(session, principal.user_id, principal.org_id, body.code)


async def _me(principal: CurrentPrincipal, session: AsyncSession) -> MeOut:
    row = (
        await session.execute(
            select(User, UserProfile, Organization)
            .join(UserProfile, UserProfile.user_id == User.id)
            .join(Organization, Organization.id == principal.org_id)
            .where(User.id == principal.user_id)
        )
    ).first()
    if row is None:
        raise NotFound()
    user, profile, org = row
    mfa = await session.scalar(
        select(MfaFactor.id)
        .where(MfaFactor.user_id == user.id, MfaFactor.confirmed_at.is_not(None))
        .limit(1)
    )
    return MeOut(
        id=user.id,
        email=user.email,
        display_name=profile.display_name,
        locale=user.locale,
        timezone=profile.timezone,
        persona=profile.persona,
        preferences=profile.preferences,
        mfa_enabled=mfa is not None,
        organization=OrganizationOut(id=org.id, name=org.name, type=org.type, role=principal.role),
    )


@router.get("/me", response_model=MeOut, tags=["profil"])
async def me(principal: CurrentPrincipal, session: TenantSession) -> MeOut:
    return await _me(principal, session)


class InvalidTimezone(AppError):
    status, code, title = 422, "invalid_timezone", "Fuseau horaire inconnu"


@router.patch("/me", response_model=MeOut, tags=["profil"])
async def update_me(
    body: ProfileUpdateIn, principal: CurrentPrincipal, session: TenantSession
) -> MeOut:
    if body.timezone is not None and body.timezone not in available_timezones():
        raise InvalidTimezone()
    profile = await session.get(UserProfile, principal.user_id)
    if profile is None:
        raise NotFound()
    for field in ("display_name", "timezone", "persona", "preferences"):
        value = getattr(body, field)
        if value is not None:
            setattr(profile, field, value)
    if body.locale is not None:
        user = await session.get(User, principal.user_id)
        assert user is not None
        user.locale = body.locale
    await session.flush()
    return await _me(principal, session)
