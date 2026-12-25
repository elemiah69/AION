"""Importe tous les modèles pour qu'Alembic et SQLAlchemy connaissent chaque table."""

from app.modules.agents.models import Agent, AgentInstruction, Conversation, Message
from app.modules.ai.models import AiProviderKey, AiSettings, AiUsage
from app.modules.audit.models import AuditLog
from app.modules.auth.models import (
    AuthIdentity,
    MfaFactor,
    PasswordResetToken,
    Session,
    User,
    UserProfile,
)
from app.modules.connectors.models import ConnectedAccount
from app.modules.organizations.models import Organization, OrganizationMember, PlatformAdmin

__all__ = [
    "Agent",
    "AgentInstruction",
    "Conversation",
    "Message",
    "AiProviderKey",
    "AiSettings",
    "AiUsage",
    "AuditLog",
    "AuthIdentity",
    "ConnectedAccount",
    "MfaFactor",
    "Organization",
    "OrganizationMember",
    "PasswordResetToken",
    "PlatformAdmin",
    "Session",
    "User",
    "UserProfile",
]
