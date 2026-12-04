"""Jetons de réinitialisation du mot de passe et recherche des identités externes.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

APP_ROLE = "aion_app"


def upgrade() -> None:
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.execute("ALTER TABLE password_reset_tokens ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY own_rows ON password_reset_tokens USING (user_id = app_current_user()) "
        "WITH CHECK (user_id = app_current_user())"
    )
    op.execute(
        "CREATE FUNCTION auth_find_reset_token(p_hash text) "
        "RETURNS TABLE (id uuid, user_id uuid, expires_at timestamptz, used_at timestamptz) "
        "LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS "
        "$$ SELECT t.id, t.user_id, t.expires_at, t.used_at FROM password_reset_tokens t "
        "WHERE t.token_hash = p_hash $$"
    )
    op.execute(
        "CREATE FUNCTION auth_find_identity(p_provider text, p_subject text) "
        "RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS "
        "$$ SELECT i.user_id FROM auth_identities i "
        "WHERE i.provider = p_provider AND i.provider_subject = p_subject $$"
    )
    for fn in ("auth_find_reset_token(text)", "auth_find_identity(text, text)"):
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON password_reset_tokens TO {APP_ROLE}")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS auth_find_identity(text, text)")
    op.execute("DROP FUNCTION IF EXISTS auth_find_reset_token(text)")
    op.drop_table("password_reset_tokens")
