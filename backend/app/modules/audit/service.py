"""Écriture dans le journal d'audit."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog


async def record(
    session: AsyncSession,
    *,
    organization_id: UUID,
    action: str,
    actor_type: str = "user",
    actor_id: UUID | None = None,
    target: str | None = None,
    ip: str | None = None,
    metadata: dict | None = None,
) -> None:
    session.add(
        AuditLog(
            organization_id=organization_id,
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            target=target,
            ip=ip,
            metadata_=metadata or {},
        )
    )
    await session.flush()
