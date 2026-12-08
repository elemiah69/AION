"""Organisations (tenants), membres et administrateurs de la plateforme."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin

ROLE_MEMBER = "member"
ROLE_ORG_ADMIN = "org_admin"


class Organization(IdMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    region: Mapped[str] = mapped_column(String(20), default="eu", server_default="eu")
    # Clé de données de l'organisation, chiffrée par la clé maîtresse (utilisée dès le sprint 3)
    data_key_encrypted: Mapped[str | None] = mapped_column(Text)
    # Date d'installation des agents préconfigurés (une seule fois par organisation)
    agents_seeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (CheckConstraint("type IN ('personal', 'team')", name="org_type"),)


class OrganizationMember(IdMixin, TimestampMixin, Base):
    __tablename__ = "organization_members"

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    invited_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id"),
        CheckConstraint("role IN ('member', 'org_admin')", name="member_role"),
    )


class PlatformAdmin(TimestampMixin, Base):
    """Administrateurs de la plateforme. Aucun accès par le rôle applicatif :
    la console d'administration utilisera un rôle base distinct (sprint 8)."""

    __tablename__ = "platform_admins"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    granted_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
