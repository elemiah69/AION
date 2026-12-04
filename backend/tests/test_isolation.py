"""Isolation entre organisations (scénario 13) et journal d'audit en ajout seul.

Ces tests passent volontairement par la base avec le rôle applicatif, sans filtre dans les
requêtes : seule la RLS doit empêcher l'accès aux données d'une autre organisation.
"""

import os

import asyncpg
import pytest


def _app_dsn() -> str:
    return os.environ["AION_DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")


async def _me(client, user) -> dict:
    return (await client.get("/api/v1/me", headers=user["headers"])).json()


async def test_audit_logs_api_only_returns_own_organization(client, make_user):
    alice, bob = await make_user("Alice"), await make_user("Bob")
    alice_logs = (await client.get("/api/v1/audit-logs", headers=alice["headers"])).json()
    bob_logs = (await client.get("/api/v1/audit-logs", headers=bob["headers"])).json()
    alice_id, bob_id = (await _me(client, alice))["id"], (await _me(client, bob))["id"]
    assert alice_logs and all(log["actor_id"] == alice_id for log in alice_logs)
    assert bob_logs and all(log["actor_id"] == bob_id for log in bob_logs)


async def test_rls_hides_other_tenant_rows_at_database_level(client, make_user):
    alice, bob = await make_user("Alice"), await make_user("Bob")
    a, b = await _me(client, alice), await _me(client, bob)
    conn = await asyncpg.connect(_app_dsn())
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('app.current_user', $1, true), "
                "set_config('app.current_org', $2, true)",
                b["id"],
                b["organization"]["id"],
            )
            orgs = {r["id"] for r in await conn.fetch("SELECT id FROM organizations")}
            users = {r["id"] for r in await conn.fetch("SELECT id FROM users")}
            logs = await conn.fetch("SELECT organization_id FROM audit_logs")
            sessions = await conn.fetch("SELECT user_id FROM sessions")
        assert {str(o) for o in orgs} == {b["organization"]["id"]}
        assert {str(u) for u in users} == {b["id"]}
        assert all(str(r["organization_id"]) == b["organization"]["id"] for r in logs)
        assert all(str(r["user_id"]) == b["id"] for r in sessions)
        assert a["organization"]["id"] not in {str(o) for o in orgs}

        # Sans contexte, l'application ne voit rien
        async with conn.transaction():
            assert await conn.fetchval("SELECT count(*) FROM users") == 0
            assert await conn.fetchval("SELECT count(*) FROM audit_logs") == 0
    finally:
        await conn.close()


async def test_cannot_write_into_another_tenant(client, make_user):
    alice, bob = await make_user("Alice"), await make_user("Bob")
    a, b = await _me(client, alice), await _me(client, bob)
    conn = await asyncpg.connect(_app_dsn())
    try:
        with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
            async with conn.transaction():
                await conn.execute(
                    "SELECT set_config('app.current_user', $1, true), "
                    "set_config('app.current_org', $2, true)",
                    b["id"],
                    b["organization"]["id"],
                )
                await conn.execute(
                    "INSERT INTO audit_logs (id, organization_id, actor_type, action) "
                    "VALUES (gen_random_uuid(), $1, 'user', 'intrusion')",
                    a["organization"]["id"],
                )
    finally:
        await conn.close()


async def test_audit_logs_are_append_only(client, make_user):
    user = await make_user()
    me = await _me(client, user)
    conn = await asyncpg.connect(_app_dsn())
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('app.current_user', $1, true), "
                "set_config('app.current_org', $2, true)",
                me["id"],
                me["organization"]["id"],
            )
            with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
                await conn.execute("DELETE FROM audit_logs")
    finally:
        await conn.close()


async def test_platform_admins_invisible_to_application(client):
    conn = await asyncpg.connect(_app_dsn())
    try:
        with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
            await conn.fetch("SELECT * FROM platform_admins")
    finally:
        await conn.close()


async def test_member_cannot_read_audit_logs(client, make_user):
    # Une organisation personnelle n'a qu'un administrateur ; on simule un membre simple
    # en forgeant un jeton de rôle member pour la même session.
    from uuid import UUID

    from app.core.security import create_access_token, decode_token

    user = await make_user()
    claims = decode_token(user["access_token"], "access")
    token = create_access_token(
        UUID(claims["sub"]), UUID(claims["org"]), "member", UUID(claims["sid"])
    )
    r = await client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403
