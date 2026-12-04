"""Fixtures de test : base PostgreSQL réelle, migrations appliquées, rôles séparés.

Variables utiles : AION_TEST_ADMIN_URL (superutilisateur, par défaut le socket local
`postgres`). La base `aion_test` est recréée à chaque session de tests.
"""

import asyncio
import base64
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

ADMIN_URL = os.environ.get(
    "AION_TEST_ADMIN_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/postgres"
)
_HOST = ADMIN_URL.split("@", 1)[1].rsplit("/", 1)[0]
DB = "aion_test"

os.environ.update(
    {
        "AION_ENV": "test",
        "AION_DATABASE_URL": f"postgresql+asyncpg://aion_app:aion_app@{_HOST}/{DB}",
        "AION_MIGRATION_DATABASE_URL": f"postgresql+asyncpg://aion_owner:aion_owner@{_HOST}/{DB}",
        "AION_JWT_SECRET": secrets.token_urlsafe(32),  # généré : aucun secret dans le dépôt
        "AION_MASTER_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "AION_REDIS_URL": "memory://",
        "AION_MAIL_BACKEND": "memory",
        "AION_GOOGLE_CLIENT_IDS": "aion-test-google-client",
        "AION_APPLE_CLIENT_IDS": "app.aion.test",
    }
)


async def _prepare_database() -> None:
    import asyncpg

    url = ADMIN_URL.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url)
    try:
        for role in ("aion_owner", "aion_app"):
            exists = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role)
            if not exists:
                await conn.execute(f"CREATE ROLE {role} LOGIN PASSWORD '{role}' NOBYPASSRLS")
        await conn.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
        await conn.execute(f"CREATE DATABASE {DB} OWNER aion_owner")
    finally:
        await conn.close()
    # citext nécessite un superutilisateur sur certaines installations : on le crée ici
    conn = await asyncpg.connect(url.rsplit("/", 1)[0] + f"/{DB}")
    try:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS citext")
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def database():
    asyncio.run(_prepare_database())
    backend = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend,
        check=True,
        env=os.environ.copy(),
    )
    yield


@pytest.fixture(autouse=True)
def _reset_state():
    from app.core import mailer, ratelimit

    ratelimit.reset_memory()
    mailer.outbox.clear()
    yield


@pytest.fixture
async def client(database):
    import httpx

    from app.db.session import dispose_engine
    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await dispose_engine()


_counter = iter(range(1_000_000))


@pytest.fixture
def make_user(client):
    async def _make(name: str = "Utilisateur") -> dict:
        email = f"user{next(_counter)}-{os.getpid()}@example.com"
        r = await client.post(
            "/api/v1/auth/signup",
            json={"email": email, "password": "un-mot-de-passe-solide", "display_name": name},
        )
        assert r.status_code == 201, r.text
        tokens = r.json()
        return {
            "email": email,
            **tokens,
            "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        }

    return _make
