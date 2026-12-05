"""Passerelle IA : clés des fournisseurs par organisation, réglages, consommation.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

APP_ROLE = "aion_app"
PROVIDERS = "provider IN ('anthropic', 'openai', 'mistral')"


def _ts() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def _org_fk() -> sa.Column:
    return sa.Column(
        "organization_id",
        sa.Uuid,
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "ai_provider_keys",
        sa.Column("id", sa.Uuid, primary_key=True),
        _org_fk(),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("secret_encrypted", sa.Text, nullable=False),
        sa.Column("last4", sa.String(4), nullable=False),
        sa.Column("created_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        *_ts(),
        sa.UniqueConstraint("organization_id", "provider"),
        sa.CheckConstraint(PROVIDERS, name="ai_key_provider"),
    )
    op.create_table(
        "ai_settings",
        sa.Column(
            "organization_id",
            sa.Uuid,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("monthly_budget_micros", sa.BigInteger, nullable=False),
        sa.Column("default_model", sa.String(80), nullable=False),
        sa.Column("fallback_enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        *_ts(),
    )
    op.create_table(
        "ai_usage",
        sa.Column("id", sa.Uuid, primary_key=True),
        _org_fk(),
        sa.Column("user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(80), nullable=False),
        sa.Column("key_source", sa.String(20), nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_micros", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error_code", sa.String(40)),
        sa.Column("latency_ms", sa.Integer, nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(PROVIDERS, name="ai_usage_provider"),
        sa.CheckConstraint(
            "key_source IN ('platform', 'organization')", name="ai_usage_key_source"
        ),
        sa.CheckConstraint("status IN ('ok', 'error', 'refused')", name="ai_usage_status"),
    )
    op.create_index("ix_ai_usage_org_created", "ai_usage", ["organization_id", "created_at"])
    op.create_index("ix_ai_usage_created_at", "ai_usage", ["created_at"])

    for table in ("ai_provider_keys", "ai_settings", "ai_usage"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    for table in ("ai_provider_keys", "ai_settings"):
        op.execute(
            f"CREATE POLICY tenant_rows ON {table} USING (organization_id = app_current_org()) "
            "WITH CHECK (organization_id = app_current_org())"
        )
    op.execute(
        "CREATE POLICY tenant_read ON ai_usage FOR SELECT USING (organization_id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY tenant_insert ON ai_usage FOR INSERT "
        "WITH CHECK (organization_id = app_current_org())"
    )
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ai_provider_keys, ai_settings TO {APP_ROLE}"
    )
    # Consommation : ajout seul (pas de modification ni de suppression par l'application)
    op.execute(f"GRANT SELECT, INSERT ON ai_usage TO {APP_ROLE}")


def downgrade() -> None:
    op.drop_table("ai_usage")
    op.drop_table("ai_settings")
    op.drop_table("ai_provider_keys")
