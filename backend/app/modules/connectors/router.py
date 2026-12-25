"""Routes : compte Google (/api/v1/connections/google) et agenda (/api/v1/calendar)."""

from datetime import datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query

from app.core import ratelimit
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentPrincipal, TenantSession
from app.modules.connectors import google, service
from app.modules.connectors.models import ConnectedAccount
from app.modules.connectors.schemas import (
    AgendaOut,
    AuthorizationOut,
    EventOut,
    GoogleCallbackIn,
    GoogleConnectionOut,
)

router = APIRouter(prefix="/api/v1", tags=["Connexions"])


def _out(account: ConnectedAccount | None) -> GoogleConnectionOut:
    if account is None:
        return GoogleConnectionOut(configured=google.configured(), status="disconnected")
    scopes = account.scopes.split()
    return GoogleConnectionOut(
        configured=google.configured(),
        status=account.status,  # type: ignore[arg-type]
        email=account.account_email or None,
        calendar=google.SCOPE_CALENDAR in scopes,
        gmail=google.SCOPE_GMAIL in scopes,
        connected_at=account.created_at,
    )


@router.get("/connections/google", response_model=GoogleConnectionOut)
async def google_connection(
    principal: CurrentPrincipal, session: TenantSession
) -> GoogleConnectionOut:
    return _out(await service.google_account(session, principal.user_id))


@router.post("/connections/google/start", response_model=AuthorizationOut)
async def start(principal: CurrentPrincipal, session: TenantSession) -> AuthorizationOut:
    """Adresse de la page d'autorisation de Google (lecture seule de l'agenda et des e-mails)."""
    return AuthorizationOut(
        authorization_url=service.start_google(principal.user_id, principal.org_id)
    )


@router.post("/connections/google/callback", response_model=GoogleConnectionOut)
async def callback(
    body: GoogleCallbackIn, principal: CurrentPrincipal, session: TenantSession
) -> GoogleConnectionOut:
    await ratelimit.hit(f"google-connect:user:{principal.user_id}", 10, 60)
    account = await service.complete_google(
        session, principal.user_id, principal.org_id, body.state, body.code
    )
    out = _out(account)
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="connection.google.connected",
        metadata={"calendar": out.calendar, "gmail": out.gmail},
    )
    await session.refresh(account)
    return _out(account)


@router.delete("/connections/google", status_code=204)
async def disconnect(principal: CurrentPrincipal, session: TenantSession) -> None:
    revoked = await service.disconnect_google(session, principal.user_id, principal.org_id)
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="connection.google.disconnected",
        metadata={"revoked_at_google": revoked},
    )


@router.get("/calendar/events", response_model=AgendaOut)
async def calendar_events(
    principal: CurrentPrincipal,
    session: TenantSession,
    days: Annotated[int, Query(ge=1, le=31)] = 7,
) -> AgendaOut:
    """Rendez-vous d'aujourd'hui et des jours suivants, dans le fuseau de l'utilisateur."""
    await ratelimit.hit(f"calendar:user:{principal.user_id}", 60, 60)
    zone = await service.user_zone(session, principal.user_id)
    today = datetime.now(zone).date()
    token = await service.google_token(principal.user_id, principal.org_id, google.SCOPE_CALENDAR)
    try:
        events, truncated = await google.list_events(
            token,
            datetime.combine(today, time.min, zone),
            datetime.combine(today + timedelta(days=days), time.min, zone),
            zone,
        )
    except google.GoogleAccessRevoked:
        await service.mark_expired(principal.user_id, principal.org_id)
        raise
    return AgendaOut(
        timezone=zone.key,
        truncated=truncated,
        events=[
            EventOut(
                title=e.title,
                start=e.start,
                end=e.end,
                all_day=e.all_day,
                calendar=e.calendar,
                location=e.location,
                link=e.link,
            )
            for e in events
        ],
    )
