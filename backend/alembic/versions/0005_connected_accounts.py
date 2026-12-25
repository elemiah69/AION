"""Comptes externes connectés (Google Agenda et Gmail en lecture).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-25
"""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

APP_ROLE = "aion_app"


def upgrade() -> None:
    op.create_table(
        "connected_accounts",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("account_email", sa.String(320), nullable=False, server_default=""),
        sa.Column("scopes", sa.Text, nullable=False),
        sa.Column("refresh_token_encrypted", sa.Text, nullable=False),
        sa.Column("access_token_encrypted", sa.Text, nullable=False),
        sa.Column("access_token_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "user_id", "provider"),
        sa.CheckConstraint("provider IN ('google')", name="connected_account_provider"),
        sa.CheckConstraint("status IN ('active', 'expired')", name="connected_account_status"),
    )
    op.execute("ALTER TABLE connected_accounts ENABLE ROW LEVEL SECURITY")
    # Un compte connecté est privé : même l'administrateur de l'organisation n'y a pas accès
    op.execute(
        "CREATE POLICY owner_rows ON connected_accounts "
        "USING (organization_id = app_current_org() AND user_id = app_current_user()) "
        "WITH CHECK (organization_id = app_current_org() AND user_id = app_current_user())"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON connected_accounts TO {APP_ROLE}")


def downgrade() -> None:
    op.drop_table("connected_accounts")
