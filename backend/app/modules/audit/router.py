"""Consultation du journal d'audit de l'organisation courante (administrateurs)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.modules.audit.models import AuditLog
from app.modules.auth.deps import Principal, TenantSession, require_org_admin

router = APIRouter(prefix="/api/v1/audit-logs", tags=["audit"])


class AuditLogOut(BaseModel):
    id: UUID
    actor_type: str
    actor_id: UUID | None
    action: str
    target: str | None
    created_at: datetime


@router.get("", response_model=list[AuditLogOut])
async def list_audit_logs(
    _: Annotated[Principal, Depends(require_org_admin)],
    session: TenantSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AuditLogOut]:
    # Aucun filtre par organisation ici : la RLS ne renvoie que les lignes du tenant courant.
    rows = await session.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    )
    return [
        AuditLogOut(
            id=r.id,
            actor_type=r.actor_type,
            actor_id=r.actor_id,
            action=r.action,
            target=r.target,
            created_at=r.created_at,
        )
        for r in rows
    ]
