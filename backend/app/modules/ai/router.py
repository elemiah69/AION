"""Routes de la passerelle IA."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from app.core import ratelimit
from app.core.errors import NotFound
from app.modules.ai import catalog, service
from app.modules.ai.models import AiUsage
from app.modules.ai.schemas import (
    ChatIn,
    KeyIn,
    KeyOut,
    ModelOut,
    ModelUsage,
    Provider,
    SettingsIn,
    SettingsOut,
    UsageOut,
)
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentPrincipal, Principal, TenantSession, require_org_admin

router = APIRouter(prefix="/api/v1/ai", tags=["IA"])
OrgAdmin = Annotated[Principal, Depends(require_org_admin)]


def _usd(micros: int) -> float:
    return round(micros / 1_000_000, 6)


@router.get("/models", response_model=list[ModelOut])
async def list_models(principal: CurrentPrincipal, session: TenantSession) -> list[ModelOut]:
    available = await service.available_providers(session, principal.org_id)
    return [
        ModelOut(
            id=m.id,
            provider=m.provider,  # type: ignore[arg-type]
            provider_label=catalog.PROVIDER_LABELS[m.provider],
            label=m.label,
            tier=m.tier,
            input_usd_per_mtok=float(m.input_per_mtok),
            output_usd_per_mtok=float(m.output_per_mtok),
            price_verified=m.price_verified,
            available=m.provider in available,
        )
        for m in catalog.MODELS
    ]


def _settings_out(row) -> SettingsOut:
    return SettingsOut(
        monthly_budget_usd=_usd(row.monthly_budget_micros),
        default_model=row.default_model,
        fallback_enabled=row.fallback_enabled,
    )


@router.get("/settings", response_model=SettingsOut)
async def get_settings(principal: CurrentPrincipal, session: TenantSession) -> SettingsOut:
    return _settings_out(await service.get_ai_settings(session, principal.org_id))


@router.patch("/settings", response_model=SettingsOut)
async def update_settings(
    body: SettingsIn, principal: OrgAdmin, session: TenantSession
) -> SettingsOut:
    row = await service.get_ai_settings(session, principal.org_id)
    if body.default_model is not None:
        if body.default_model not in catalog.BY_ID:
            raise service.UnknownModel(f"Modèle inconnu : {body.default_model}")
        row.default_model = body.default_model
    if body.monthly_budget_usd is not None:
        row.monthly_budget_micros = round(body.monthly_budget_usd * 1_000_000)
    if body.fallback_enabled is not None:
        row.fallback_enabled = body.fallback_enabled
    await session.flush()
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="ai.settings.updated",
        metadata=body.model_dump(exclude_none=True),
    )
    return _settings_out(row)


@router.get("/keys", response_model=list[KeyOut])
async def list_keys(principal: OrgAdmin, session: TenantSession) -> list[KeyOut]:
    keys = await service.org_keys(session, principal.org_id)
    return [
        KeyOut(provider=k.provider, last4=k.last4, created_at=k.created_at)  # type: ignore[arg-type]
        for k in keys.values()
    ]


@router.put("/keys/{provider}", response_model=KeyOut)
async def set_key(
    provider: Provider, body: KeyIn, principal: OrgAdmin, session: TenantSession
) -> KeyOut:
    row = await service.set_org_key(
        session, principal.org_id, principal.user_id, provider, body.api_key.strip()
    )
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="ai.key.set",
        target=provider,
        metadata={"last4": row.last4},
    )
    await session.refresh(row)
    return KeyOut(provider=provider, last4=row.last4, created_at=row.created_at)


@router.delete("/keys/{provider}", status_code=204)
async def delete_key(provider: Provider, principal: OrgAdmin, session: TenantSession) -> None:
    row = (await service.org_keys(session, principal.org_id)).get(provider)
    if row is None:
        raise NotFound("Aucune clé enregistrée pour ce fournisseur")
    await session.delete(row)
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="ai.key.deleted",
        target=provider,
    )


@router.get("/usage", response_model=UsageOut)
async def usage(principal: CurrentPrincipal, session: TenantSession) -> UsageOut:
    settings = await service.get_ai_settings(session, principal.org_id)
    start = service.month_start()
    rows = (
        await session.execute(
            select(
                AiUsage.model,
                func.count(),
                func.coalesce(func.sum(AiUsage.input_tokens), 0),
                func.coalesce(func.sum(AiUsage.output_tokens), 0),
                func.coalesce(func.sum(AiUsage.cost_micros), 0),
                func.count().filter(AiUsage.status == "error"),
            )
            .where(AiUsage.organization_id == principal.org_id, AiUsage.created_at >= start)
            .group_by(AiUsage.model)
            .order_by(func.sum(AiUsage.cost_micros).desc())
        )
    ).all()
    spent = sum(int(r[4]) for r in rows)
    return UsageOut(
        month=start.strftime("%Y-%m"),
        spent_usd=_usd(spent),
        budget_usd=_usd(settings.monthly_budget_micros),
        remaining_usd=_usd(max(settings.monthly_budget_micros - spent, 0)),
        calls=sum(int(r[1]) for r in rows),
        errors=sum(int(r[5]) for r in rows),
        by_model=[
            ModelUsage(
                model=r[0],
                calls=int(r[1]),
                input_tokens=int(r[2]),
                output_tokens=int(r[3]),
                cost_usd=_usd(int(r[4])),
            )
            for r in rows
        ],
    )


@router.post(
    "/chat",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def chat(
    body: ChatIn, request: Request, principal: CurrentPrincipal, session: TenantSession
) -> StreamingResponse:
    """Réponse en flux (Server-Sent Events) : `start`, `delta`, `fallback`, `done` ou `error`."""
    await ratelimit.hit(f"ai-chat:user:{principal.user_id}", 30, 60)
    candidates = await service.plan_chat(session, principal.org_id, body.model)
    await session.commit()  # réglages créés au premier appel ; le flux a sa propre transaction
    return StreamingResponse(
        service.stream_chat(
            principal.user_id,
            principal.org_id,
            candidates,
            body.system,
            [m.model_dump() for m in body.messages],
            body.max_tokens,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
