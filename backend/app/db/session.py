"""Sessions base de données et contexte tenant.

Chaque transaction applicative fixe `app.current_user` et `app.current_org` avec
set_config(..., true) : la valeur ne vit que le temps de la transaction, et les politiques
RLS de PostgreSQL filtrent toutes les lignes sur ces valeurs. Le rôle de connexion de
l'application n'est pas propriétaire des tables et ne peut pas contourner la RLS.
"""

from collections.abc import AsyncIterator
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        _engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine, _sessionmaker = None, None


def _maker() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def set_tenant_context(
    session: AsyncSession, user_id: UUID | None, org_id: UUID | None
) -> None:
    await session.execute(
        text(
            "SELECT set_config('app.current_user', :u, true), "
            "set_config('app.current_org', :o, true)"
        ),
        {"u": str(user_id) if user_id else "", "o": str(org_id) if org_id else ""},
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    """Session sans contexte tenant (inscription, connexion). Commit en fin de requête."""
    async with _maker()() as session:
        try:
            await set_tenant_context(session, None, None)
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise
