"""Tables de la passerelle IA : clés des organisations, réglages, consommation."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin

_PROVIDER_CHECK = "provider IN ('anthropic', 'openai', 'mistral')"


class AiProviderKey(IdMixin, TimestampMixin, Base):
    """Clé API d'un fournisseur apportée par l'organisation, chiffrée par sa clé de données."""

    __tablename__ = "ai_provider_keys"

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    secret_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    last4: Mapped[str] = mapped_column(String(4), nullable=False)
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("organization_id", "provider"),
        CheckConstraint(_PROVIDER_CHECK, name="ai_key_provider"),
    )


class AiSettings(TimestampMixin, Base):
    __tablename__ = "ai_settings"

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    # Budget mensuel en micro-dollars (1 $ = 1 000 000)
    monthly_budget_micros: Mapped[int] = mapped_column(BigInteger, nullable=False)
    default_model: Mapped[str] = mapped_column(String(80), nullable=False)
    fallback_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AiUsage(IdMixin, Base):
    """Une ligne par appel à un fournisseur (réussi ou non). Ajout seul."""

    __tablename__ = "ai_usage"

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    key_source: Mapped[str] = mapped_column(String(20), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_micros: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(40))
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # chat | routing | agent_builder : à quoi a servi l'appel
    purpose: Mapped[str] = mapped_column(String(20), nullable=False, default="chat")
    agent_id: Mapped[UUID | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"))
    conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint(_PROVIDER_CHECK, name="ai_usage_provider"),
        CheckConstraint("key_source IN ('platform', 'organization')", name="ai_usage_key_source"),
        CheckConstraint("status IN ('ok', 'error', 'refused')", name="ai_usage_status"),
    )
