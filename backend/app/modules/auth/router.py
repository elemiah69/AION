"""Routes d'authentification et de profil courant."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.db.session import get_session
from app.modules.auth import service
from app.modules.auth.deps import CurrentPrincipal, TenantSession
from app.modules.auth.models import MfaFactor, User, UserProfile
from app.modules.auth.schemas import (
    LoginIn,
    MeOut,
    MfaChallenge,
    MfaConfirmIn,
    MfaSetupOut,
    MfaVerifyIn,
    OrganizationOut,
    RefreshIn,
    SignupIn,
    TokenPair,
)
from app.modules.organizations.models import Organization

router = APIRouter(prefix="/api/v1", tags=["auth"])
PublicSession = Annotated[AsyncSession, Depends(get_session)]


def _client(request: Request) -> tuple[str | None, str | None]:
    device = (request.headers.get("user-agent") or "")[:200] or None
    return device, request.client.host if request.client else None


@router.post("/auth/signup", response_model=TokenPair, status_code=201)
async def signup(body: SignupIn, request: Request, session: PublicSession) -> TokenPair:
    device, ip = _client(request)
    return await service.signup(session, body.email, body.password, body.display_name, device, ip)


@router.post("/auth/login", response_model=TokenPair | MfaChallenge)
async def login(body: LoginIn, request: Request, session: PublicSession):
    device, ip = _client(request)
    return await service.login(session, body.email, body.password, device, ip)


@router.post("/auth/mfa/verify", response_model=TokenPair)
async def mfa_verify(body: MfaVerifyIn, request: Request, session: PublicSession) -> TokenPair:
    device, ip = _client(request)
    return await service.verify_mfa_login(session, body.mfa_token, body.code, device, ip)


@router.post("/auth/refresh", response_model=TokenPair)
async def refresh(body: RefreshIn, session: PublicSession) -> TokenPair:
    return await service.refresh(session, body.refresh_token)


@router.post("/auth/logout", status_code=204)
async def logout(principal: CurrentPrincipal, session: TenantSession) -> None:
    await service.logout(session, principal.session_id, principal.user_id, principal.org_id)


@router.post("/auth/mfa/setup", response_model=MfaSetupOut)
async def mfa_setup(principal: CurrentPrincipal, session: TenantSession) -> MfaSetupOut:
    secret, uri = await service.start_mfa_setup(session, principal.user_id)
    return MfaSetupOut(secret=secret, otpauth_uri=uri)


@router.post("/auth/mfa/confirm", status_code=204)
async def mfa_confirm(
    body: MfaConfirmIn, principal: CurrentPrincipal, session: TenantSession
) -> None:
    await service.confirm_mfa(session, principal.user_id, principal.org_id, body.code)


@router.get("/me", response_model=MeOut, tags=["profil"])
async def me(principal: CurrentPrincipal, session: TenantSession) -> MeOut:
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
        mfa_enabled=mfa is not None,
        organization=OrganizationOut(id=org.id, name=org.name, type=org.type, role=principal.role),
    )
