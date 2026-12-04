"""Identité, organisations, sessions, journal d'audit et politiques RLS.

Revision ID: 0001
Revises:
Create Date: 2026-12-04

Prérequis : les rôles `aion_owner` (exécute les migrations) et `aion_app` (connexion de
l'application, sans droit de propriétaire) existent. Voir infra/postgres/init-roles.sql.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

APP_ROLE = "aion_app"


def _run_sql(block: str) -> None:
    """Exécute plusieurs instructions (asyncpg n'en accepte qu'une par appel).
    Découpe sur les points-virgules hors des corps de fonction délimités par $$."""
    parts, buf, in_body = [], [], False
    for chunk in block.split("$$"):
        if in_body:
            buf.append("$$" + chunk + "$$")
        else:
            pieces = chunk.split(";")
            buf.append(pieces[0])
            for piece in pieces[1:]:
                parts.append("".join(buf))
                buf = [piece]
        in_body = not in_body
    parts.append("".join(buf))
    for statement in parts:
        if statement.strip():
            op.execute(statement)


def _ts() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    # Contexte de la transaction courante, fixé par l'application (app/db/session.py)
    _run_sql("""
        CREATE FUNCTION app_current_user() RETURNS uuid LANGUAGE sql STABLE AS
        $$ SELECT nullif(current_setting('app.current_user', true), '')::uuid $$;
        CREATE FUNCTION app_current_org() RETURNS uuid LANGUAGE sql STABLE AS
        $$ SELECT nullif(current_setting('app.current_org', true), '')::uuid $$;
    """)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("email", pg.CITEXT, nullable=False, unique=True),
        sa.Column("password_hash", sa.Text),
        sa.Column("email_verified_at", sa.DateTime(timezone=True)),
        sa.Column("locale", sa.String(10), server_default="fr", nullable=False),
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        *_ts(),
        sa.CheckConstraint("status IN ('active', 'suspended', 'deleted')", name="users_status"),
    )
    op.create_table(
        "user_profiles",
        sa.Column(
            "user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("avatar_key", sa.Text),
        sa.Column("timezone", sa.String(64), server_default="UTC", nullable=False),
        sa.Column("persona", sa.String(40)),
        sa.Column("preferences", pg.JSONB, server_default="{}", nullable=False),
        *_ts(),
    )
    op.create_table(
        "auth_identities",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("provider_subject", sa.Text, nullable=False),
        *_ts(),
        sa.UniqueConstraint("provider", "provider_subject"),
    )
    op.create_table(
        "mfa_factors",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("type", sa.String(20), server_default="totp", nullable=False),
        sa.Column("secret_encrypted", sa.Text, nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        *_ts(),
    )
    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("region", sa.String(20), server_default="eu", nullable=False),
        sa.Column("data_key_encrypted", sa.Text),
        *_ts(),
        sa.CheckConstraint("type IN ('personal', 'team')", name="org_type"),
    )
    op.create_table(
        "organization_members",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("invited_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        *_ts(),
        sa.UniqueConstraint("organization_id", "user_id"),
        sa.CheckConstraint("role IN ('member', 'org_admin')", name="member_role"),
    )
    op.create_table(
        "platform_admins",
        sa.Column(
            "user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("granted_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        *_ts(),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("refresh_token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("previous_token_hash", sa.String(64), index=True),
        sa.Column("device", sa.String(200)),
        sa.Column("ip", pg.INET),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        *_ts(),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("actor_id", sa.Uuid),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("target", sa.String(200)),
        sa.Column("ip", pg.INET),
        sa.Column("metadata", pg.JSONB, server_default="{}", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_audit_logs_org_created", "audit_logs", ["organization_id", "created_at"])

    # ---- Row Level Security -------------------------------------------------------------
    for table in (
        "users",
        "user_profiles",
        "auth_identities",
        "mfa_factors",
        "sessions",
        "organizations",
        "organization_members",
        "platform_admins",
        "audit_logs",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")

    # Données personnelles : visibles uniquement par leur propriétaire
    op.execute(
        "CREATE POLICY own_user ON users USING (id = app_current_user()) "
        "WITH CHECK (id = app_current_user())"
    )
    for table in ("user_profiles", "auth_identities", "mfa_factors", "sessions"):
        op.execute(
            f"CREATE POLICY own_rows ON {table} USING (user_id = app_current_user()) "
            "WITH CHECK (user_id = app_current_user())"
        )

    # Organisations : l'organisation du contexte, ou celles dont on est membre
    _run_sql("""
        CREATE POLICY member_read ON organizations FOR SELECT USING (
            id = app_current_org()
            OR id IN (SELECT organization_id FROM organization_members
                      WHERE user_id = app_current_user()));
        CREATE POLICY create_own ON organizations FOR INSERT
            WITH CHECK (app_current_user() IS NOT NULL AND id = app_current_org());
        CREATE POLICY update_current ON organizations FOR UPDATE
            USING (id = app_current_org()) WITH CHECK (id = app_current_org());

        CREATE POLICY member_rows ON organization_members
            USING (user_id = app_current_user() OR organization_id = app_current_org())
            WITH CHECK (organization_id = app_current_org());

        CREATE POLICY tenant_read ON audit_logs FOR SELECT
            USING (organization_id = app_current_org());
        CREATE POLICY tenant_insert ON audit_logs FOR INSERT
            WITH CHECK (organization_id = app_current_org());
    """)
    # platform_admins : RLS active sans politique ni droit => invisible pour l'application

    # Journal d'audit en ajout seul, y compris pour le propriétaire
    _run_sql("""
        CREATE FUNCTION audit_logs_immutable() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN RAISE EXCEPTION 'audit_logs est en ajout seul'; END $$;
        CREATE TRIGGER audit_logs_no_update BEFORE UPDATE OR DELETE ON audit_logs
            FOR EACH ROW EXECUTE FUNCTION audit_logs_immutable();
    """)

    # ---- Fonctions d'authentification ----------------------------------------------------
    # Avant connexion, l'application ne connaît pas l'utilisateur et la RLS lui cache la table
    # users. Ces fonctions SECURITY DEFINER exposent uniquement la recherche nécessaire.
    _run_sql("""
        CREATE FUNCTION auth_find_user(p_email citext)
        RETURNS TABLE (id uuid, password_hash text, status text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS
        $$ SELECT u.id, u.password_hash, u.status FROM users u WHERE u.email = p_email $$;

        CREATE FUNCTION auth_find_session(p_hash text)
        RETURNS TABLE (id uuid, user_id uuid, organization_id uuid, expires_at timestamptz,
                       revoked_at timestamptz, is_previous boolean)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS
        $$ SELECT s.id, s.user_id, s.organization_id, s.expires_at, s.revoked_at,
                  s.refresh_token_hash <> p_hash
           FROM sessions s
           WHERE s.refresh_token_hash = p_hash OR s.previous_token_hash = p_hash
           LIMIT 1 $$;

        REVOKE ALL ON FUNCTION auth_find_user(citext) FROM PUBLIC;
        REVOKE ALL ON FUNCTION auth_find_session(text) FROM PUBLIC;
    """)

    # ---- Droits du rôle applicatif -------------------------------------------------------
    _run_sql(f"""
        GRANT USAGE ON SCHEMA public TO {APP_ROLE};
        GRANT SELECT, INSERT, UPDATE, DELETE ON users, user_profiles, auth_identities,
            mfa_factors, sessions, organizations, organization_members TO {APP_ROLE};
        GRANT SELECT, INSERT ON audit_logs TO {APP_ROLE};
        GRANT EXECUTE ON FUNCTION app_current_user(), app_current_org(),
            auth_find_user(citext), auth_find_session(text) TO {APP_ROLE};
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS auth_find_session(text), auth_find_user(citext)")
    op.execute("DROP POLICY IF EXISTS member_read ON organizations")
    for table in (
        "audit_logs",
        "sessions",
        "platform_admins",
        "organization_members",
        "organizations",
        "mfa_factors",
        "auth_identities",
        "user_profiles",
        "users",
    ):
        op.drop_table(table)
    op.execute(
        "DROP FUNCTION IF EXISTS audit_logs_immutable(), app_current_org(), app_current_user()"
    )
