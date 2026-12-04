"""Importe tous les modèles pour qu'Alembic et SQLAlchemy connaissent chaque table."""

from app.modules.audit.models import AuditLog
from app.modules.auth.models import (
    AuthIdentity,
    MfaFactor,
    PasswordResetToken,
    Session,
    User,
    UserProfile,
)
from app.modules.organizations.models import Organization, OrganizationMember, PlatformAdmin

__all__ = [
    "AuditLog",
    "AuthIdentity",
    "MfaFactor",
    "Organization",
    "OrganizationMember",
    "PasswordResetToken",
    "PlatformAdmin",
    "Session",
    "User",
    "UserProfile",
]
