"""Migrations exécutées avec le rôle propriétaire (AION_MIGRATION_DATABASE_URL)."""

import asyncio

from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from app.core.config import get_settings
from app.db import models  # noqa: F401  (enregistre toutes les tables)
from app.db.base import Base

target_metadata = Base.metadata


def _run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    url = context.config.attributes.get("url") or get_settings().migration_database_url
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Le mode hors ligne n'est pas pris en charge")
asyncio.run(run_migrations_online())
