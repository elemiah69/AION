"""Agents, instructions versionnées, conversations et messages ; consommation par agent.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-06
"""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

APP_ROLE = "aion_app"


def _ts() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def _created() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _fk(name: str, table: str, ondelete: str, nullable: bool = False) -> sa.Column:
    return sa.Column(
        name, sa.Uuid, sa.ForeignKey(f"{table}.id", ondelete=ondelete), nullable=nullable
    )


def upgrade() -> None:
    op.add_column("organizations", sa.Column("agents_seeded_at", sa.DateTime(timezone=True)))
    op.create_table(
        "agents",
        sa.Column("id", sa.Uuid, primary_key=True),
        _fk("organization_id", "organizations", "CASCADE"),
        _fk("owner_id", "users", "SET NULL", nullable=True),
        sa.Column("template_code", sa.String(40)),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("avatar", sa.String(16), nullable=False),
        sa.Column("description", sa.String(400), nullable=False, server_default=""),
        sa.Column("domain", sa.String(120), nullable=False, server_default=""),
        sa.Column("model_id", sa.String(80)),
        sa.Column("autonomy_level", sa.SmallInteger, nullable=False, server_default="2"),
        sa.Column("monthly_budget_micros", sa.BigInteger),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        *_ts(),
        sa.CheckConstraint("autonomy_level BETWEEN 1 AND 4", name="agent_autonomy"),
    )
    op.create_index("ix_agents_organization_id", "agents", ["organization_id"])
    op.create_table(
        "agent_instructions",
        sa.Column("id", sa.Uuid, primary_key=True),
        _fk("organization_id", "organizations", "CASCADE"),
        _fk("agent_id", "agents", "CASCADE"),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        _fk("created_by", "users", "SET NULL", nullable=True),
        _created(),
        sa.UniqueConstraint("agent_id", "version"),
    )
    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid, primary_key=True),
        _fk("organization_id", "organizations", "CASCADE"),
        _fk("user_id", "users", "CASCADE"),
        _fk("agent_id", "agents", "SET NULL", nullable=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        *_ts(),
    )
    op.create_index("ix_conversations_user_updated", "conversations", ["user_id", "updated_at"])
    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid, primary_key=True),
        _fk("organization_id", "organizations", "CASCADE"),
        _fk("user_id", "users", "CASCADE"),
        _fk("conversation_id", "conversations", "CASCADE"),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        _fk("agent_id", "agents", "SET NULL", nullable=True),
        sa.Column("model", sa.String(80)),
        sa.Column("input_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_micros", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="ok"),
        sa.Column("error_code", sa.String(40)),
        _created(),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="message_role"),
        sa.CheckConstraint("status IN ('ok', 'error', 'interrupted')", name="message_status"),
    )
    op.create_index(
        "ix_messages_conversation_created", "messages", ["conversation_id", "created_at"]
    )

    op.add_column(
        "ai_usage", sa.Column("purpose", sa.String(20), nullable=False, server_default="chat")
    )
    op.add_column("ai_usage", _fk("agent_id", "agents", "SET NULL", nullable=True))
    op.add_column("ai_usage", _fk("conversation_id", "conversations", "SET NULL", nullable=True))
    op.create_check_constraint(
        "ai_usage_purpose", "ai_usage", "purpose IN ('chat', 'routing', 'agent_builder')"
    )
    op.create_index("ix_ai_usage_agent_created", "ai_usage", ["agent_id", "created_at"])

    for table in ("agents", "agent_instructions", "conversations", "messages"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    # Les agents sont partagés dans l'organisation
    op.execute(
        "CREATE POLICY tenant_rows ON agents USING (organization_id = app_current_org()) "
        "WITH CHECK (organization_id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY tenant_read ON agent_instructions FOR SELECT "
        "USING (organization_id = app_current_org())"
    )
    op.execute(
        "CREATE POLICY tenant_insert ON agent_instructions FOR INSERT "
        "WITH CHECK (organization_id = app_current_org())"
    )
    # Les conversations sont privées : ni les autres membres ni l'administrateur ne les lisent
    for table in ("conversations", "messages"):
        op.execute(
            f"CREATE POLICY owner_rows ON {table} "
            "USING (organization_id = app_current_org() AND user_id = app_current_user()) "
            "WITH CHECK (organization_id = app_current_org() AND user_id = app_current_user())"
        )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON agents, conversations TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT ON agent_instructions TO {APP_ROLE}")
    # Un message n'est jamais modifié ; il disparaît avec sa conversation
    op.execute(f"GRANT SELECT, INSERT, DELETE ON messages TO {APP_ROLE}")


def downgrade() -> None:
    op.drop_index("ix_ai_usage_agent_created", table_name="ai_usage")
    op.drop_constraint("ai_usage_purpose", "ai_usage", type_="check")
    op.drop_column("ai_usage", "conversation_id")
    op.drop_column("ai_usage", "agent_id")
    op.drop_column("ai_usage", "purpose")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("agent_instructions")
    op.drop_table("agents")
    op.drop_column("organizations", "agents_seeded_at")
