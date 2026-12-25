"""Comptes externes connectés par un utilisateur (Google aujourd'hui)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin

STATUS_ACTIVE = "active"
STATUS_EXPIRED = "expired"  # accès retiré ou expiré chez le fournisseur : à reconnecter


class ConnectedAccount(IdMixin, TimestampMixin, Base):
    """Compte privé de l'utilisateur. Les jetons sont chiffrés par la clé de l'organisation."""

    __tablename__ = "connected_accounts"

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    account_email: Mapped[str] = mapped_column(String(320), nullable=False, default="")
    scopes: Mapped[str] = mapped_column(Text, nullable=False)  # séparés par des espaces
    refresh_token_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    access_token_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    access_token_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=STATUS_ACTIVE)

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", "provider"),
        CheckConstraint("provider IN ('google')", name="connected_account_provider"),
        CheckConstraint("status IN ('active', 'expired')", name="connected_account_status"),
    )
