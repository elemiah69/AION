"""Crée les rôles et une base vide pour le développement ou les tests de bout en bout.

Usage : python scripts/prepare_db.py <nom_base>   (AION_ADMIN_URL = superutilisateur)
Ne pas utiliser en production : les mots de passe des rôles sont ceux du développement.
"""

import asyncio
import os
import sys

import asyncpg


async def main(db: str) -> None:
    url = os.environ.get("AION_ADMIN_URL", "postgresql://postgres:postgres@localhost:5432/postgres")
    conn = await asyncpg.connect(url)
    try:
        for role in ("aion_owner", "aion_app"):
            if not await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role):
                await conn.execute(f"CREATE ROLE {role} LOGIN PASSWORD '{role}' NOBYPASSRLS")
        await conn.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{db}" OWNER aion_owner')
    finally:
        await conn.close()
    conn = await asyncpg.connect(url.rsplit("/", 1)[0] + f"/{db}")
    try:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS citext")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
