"""Dépendances FastAPI : utilisateur courant, session base avec contexte tenant, rôles."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Forbidden, NotAuthenticated
from app.core.security import decode_token
from app.db.session import _maker, set_tenant_context
from app.modules.auth.models import Session
from app.modules.organizations.models import ROLE_ORG_ADMIN

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    org_id: UUID
    role: str
    session_id: UUID


async def get_principal(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if creds is None:
        raise NotAuthenticated()
    claims = decode_token(creds.credentials, "access")
    return Principal(UUID(claims["sub"]), UUID(claims["org"]), claims["role"], UUID(claims["sid"]))


async def get_tenant_session(
    principal: Annotated[Principal, Depends(get_principal)],
) -> AsyncIterator[AsyncSession]:
    """Session limitée par la RLS à l'utilisateur et à l'organisation du jeton.
    Vérifie aussi que la session de connexion n'a pas été révoquée (déconnexion immédiate)."""
    async with _maker()() as session:
        try:
            await set_tenant_context(session, principal.user_id, principal.org_id)
            row = (
                await session.execute(
                    select(Session.revoked_at).where(Session.id == principal.session_id)
                )
            ).first()
            if row is None or row.revoked_at is not None:
                raise NotAuthenticated("Session révoquée")
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


def require_org_admin(principal: Annotated[Principal, Depends(get_principal)]) -> Principal:
    if principal.role != ROLE_ORG_ADMIN:
        raise Forbidden("Réservé aux administrateurs de l'organisation")
    return principal


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]
# scope="function" : la transaction est validée AVANT l'envoi de la réponse. Sinon le client
# peut recevoir sa réponse (par ex. un jeton) et refaire une requête avant que les données ne
# soient enregistrées (« Session révoquée » juste après une connexion).
TenantSession = Annotated[AsyncSession, Depends(get_tenant_session, scope="function")]
