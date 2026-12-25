"""Passerelle IA : choix du modèle et de la clé, budget, appel en flux, repli, consommation."""

import asyncio
import json
import time
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import log
from app.db.session import _maker, set_tenant_context
from app.modules.ai import catalog, providers
from app.modules.ai.models import AiProviderKey, AiSettings, AiUsage
from app.modules.organizations.keys import org_data_key


class UnknownModel(AppError):
    status, code, title = 422, "ai_unknown_model", "Modèle inconnu"


class ProviderNotConfigured(AppError):
    status, code, title = 409, "ai_provider_not_configured", "Fournisseur non configuré"


class BudgetExceeded(AppError):
    status, code, title = 429, "ai_budget_exceeded", "Budget IA du mois atteint"


@dataclass(frozen=True)
class Candidate:
    model: catalog.ModelInfo
    api_key: str
    key_source: str  # platform | organization


def _platform_key(provider: str) -> str:
    return str(getattr(get_settings(), f"{provider}_api_key", "") or "")


def _aad(org_id: UUID, provider: str) -> bytes:
    return f"ai-key:{org_id}:{provider}".encode()


async def get_ai_settings(session: AsyncSession, org_id: UUID) -> AiSettings:
    row = await session.get(AiSettings, org_id)
    if row is None:
        row = AiSettings(
            organization_id=org_id,
            monthly_budget_micros=int(get_settings().ai_default_monthly_budget_usd * 1_000_000),
            default_model=catalog.DEFAULT_MODEL,
            fallback_enabled=True,
        )
        session.add(row)
        await session.flush()
    return row


async def org_keys(session: AsyncSession, org_id: UUID) -> dict[str, AiProviderKey]:
    rows = (
        await session.scalars(select(AiProviderKey).where(AiProviderKey.organization_id == org_id))
    ).all()
    return {r.provider: r for r in rows}


async def available_providers(session: AsyncSession, org_id: UUID) -> set[str]:
    own = await org_keys(session, org_id)
    return {p for p in catalog.PROVIDERS if p in own or _platform_key(p)}


async def set_org_key(
    session: AsyncSession, org_id: UUID, user_id: UUID, provider: str, api_key: str
) -> AiProviderKey:
    data_key = await org_data_key(session, org_id)
    secret = crypto.encrypt_with(data_key, api_key, _aad(org_id, provider))
    existing = (await org_keys(session, org_id)).get(provider)
    if existing:
        existing.secret_encrypted, existing.last4, existing.created_by = (
            secret,
            api_key[-4:],
            user_id,
        )
        row = existing
    else:
        row = AiProviderKey(
            organization_id=org_id,
            provider=provider,
            secret_encrypted=secret,
            last4=api_key[-4:],
            created_by=user_id,
        )
        session.add(row)
    await session.flush()
    return row


def month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


async def month_spent(session: AsyncSession, org_id: UUID) -> int:
    total = await session.scalar(
        select(func.coalesce(func.sum(AiUsage.cost_micros), 0)).where(
            AiUsage.organization_id == org_id, AiUsage.created_at >= month_start()
        )
    )
    return int(total or 0)


async def agent_month_spent(session: AsyncSession, agent_id: UUID) -> int:
    total = await session.scalar(
        select(func.coalesce(func.sum(AiUsage.cost_micros), 0)).where(
            AiUsage.agent_id == agent_id, AiUsage.created_at >= month_start()
        )
    )
    return int(total or 0)


async def plan_chat(
    session: AsyncSession,
    org_id: UUID,
    model_id: str | None,
    *,
    agent_id: UUID | None = None,
    agent_budget_micros: int | None = None,
) -> list[Candidate]:
    """Liste ordonnée des modèles à essayer (le demandé, puis les replis possibles).
    Lève une erreur si un budget est atteint ou si aucun fournisseur n'est utilisable."""
    settings = await get_ai_settings(session, org_id)
    model = catalog.BY_ID.get(model_id or settings.default_model)
    if model is None:
        raise UnknownModel(f"Modèle inconnu : {model_id}")
    if await month_spent(session, org_id) >= settings.monthly_budget_micros:
        raise BudgetExceeded(
            "Le budget IA de ce mois est atteint. Un administrateur peut le relever."
        )
    if (
        agent_id is not None
        and agent_budget_micros is not None
        and await agent_month_spent(session, agent_id) >= agent_budget_micros
    ):
        raise BudgetExceeded("Le budget de cet agent pour ce mois est atteint.")
    own = await org_keys(session, org_id)
    data_key: bytes | None = None

    async def key_for(provider: str) -> tuple[str, str] | None:
        nonlocal data_key
        if provider in own:
            data_key = data_key or await org_data_key(session, org_id)
            secret = crypto.decrypt_with(
                data_key, own[provider].secret_encrypted, _aad(org_id, provider)
            )
            return secret, "organization"
        platform = _platform_key(provider)
        return (platform, "platform") if platform else None

    chain = [model] + (catalog.fallback_chain(model) if settings.fallback_enabled else [])
    candidates = []
    for m in chain:
        found = await key_for(m.provider)
        if found:
            candidates.append(Candidate(m, found[0], found[1]))
    if not candidates or candidates[0].model.id != model.id:
        raise ProviderNotConfigured(
            f"Aucune clé {catalog.PROVIDER_LABELS[model.provider]} n'est configurée."
        )
    return candidates


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@dataclass(frozen=True)
class UsageContext:
    """Imputation d'un appel : à quoi il sert, pour quel agent et quelle conversation."""

    purpose: str = "chat"  # chat | routing | agent_builder
    agent_id: UUID | None = None
    conversation_id: UUID | None = None


async def _record(user_id: UUID, org_id: UUID, rows: list[AiUsage]) -> None:
    """Enregistre la consommation dans une transaction propre (le flux dure plus longtemps
    que la requête qui l'a ouvert)."""
    if not rows:
        return
    async with _maker()() as session:
        await set_tenant_context(session, user_id, org_id)
        session.add_all(rows)
        await session.commit()


class Toolset(Protocol):
    """Outils mis à disposition du modèle pendant une réponse."""

    specs: tuple[providers.ToolSpec, ...]

    async def run(self, name: str, args: dict) -> tuple[str, bool]: ...


MAX_TOOL_ROUNDS = 6  # au-delà, le modèle doit conclure avec ce qu'il a lu


async def _run_tools(
    toolset: Toolset, calls: list[providers.ToolCall]
) -> list[tuple[providers.ToolCall, str, bool]]:
    async def one(call: providers.ToolCall):
        if call.args is None:
            return call, "Paramètres illisibles : recommence avec un JSON valide", True
        content, is_error = await toolset.run(call.name, call.args)
        return call, content, is_error

    return list(await asyncio.gather(*(one(c) for c in calls)))


async def run_chat(
    user_id: UUID,
    org_id: UUID,
    candidates: list[Candidate],
    system: str | None,
    messages: list[dict],
    max_tokens: int,
    context: UsageContext | None = None,
    toolset: Toolset | None = None,
) -> AsyncIterator[tuple[str, dict]]:
    """Événements : start, tool*, delta*, fallback?, done | error. Le repli n'a lieu que si le
    fournisseur échoue avant d'avoir produit du texte, et seulement pour une erreur passagère.
    Avec des outils, le modèle est rappelé tant qu'il en demande ; `done` donne les totaux.
    La consommation est enregistrée à la fin, même si le client se déconnecte."""
    ctx = context or UsageContext()
    usage_rows: list[AiUsage] = []
    specs = toolset.specs if toolset else ()

    def usage(cand: Candidate, started: float, **fields) -> AiUsage:
        return AiUsage(
            organization_id=org_id,
            user_id=user_id,
            provider=cand.model.provider,
            model=cand.model.id,
            key_source=cand.key_source,
            purpose=ctx.purpose,
            agent_id=ctx.agent_id,
            conversation_id=ctx.conversation_id,
            latency_ms=int((time.monotonic() - started) * 1000),
            **fields,
        )

    try:
        for index, cand in enumerate(candidates):
            m = cand.model
            turns = list(messages)
            started = time.monotonic()
            emitted = False
            yield "start", {"model": m.id, "provider": m.provider}
            try:
                for round_ in range(MAX_TOOL_ROUNDS + 1):
                    started = time.monotonic()
                    req = providers.ChatRequest(
                        m.id, system, turns, max_tokens, specs, round_ < MAX_TOOL_ROUNDS
                    )
                    final: providers.Final | None = None
                    separate = emitted  # le texte repris après un outil forme un paragraphe
                    async for event in providers.stream(m.provider, cand.api_key, req):
                        if isinstance(event, providers.TextDelta):
                            emitted = True
                            text = f"\n\n{event.text}" if separate else event.text
                            separate = False
                            yield "delta", {"text": text}
                        else:
                            final = event
                    if final is None:
                        raise providers.ProviderError("provider_error", "Réponse vide", True)
                    refused = final.stop_reason == "refusal"
                    usage_rows.append(
                        usage(
                            cand,
                            started,
                            input_tokens=final.input_tokens,
                            output_tokens=final.output_tokens,
                            cost_micros=catalog.cost_micros(
                                m, final.input_tokens, final.output_tokens
                            ),
                            status="refused" if refused else "ok",
                        )
                    )
                    if not (toolset and final.tool_calls and final.assistant_message):
                        break
                    for name in dict.fromkeys(c.name for c in final.tool_calls):
                        yield "tool", {"name": name}
                    results = await _run_tools(toolset, final.tool_calls)
                    turns = [
                        *turns,
                        final.assistant_message,
                        *providers.tool_result_messages(m.provider, results),
                    ]
                mine = [r for r in usage_rows if r.model == m.id and r.status != "error"]
                cost = sum(r.cost_micros for r in mine)
                yield (
                    "done",
                    {
                        "model": m.id,
                        "served_model": final.served_model,
                        "input_tokens": sum(r.input_tokens for r in mine),
                        "output_tokens": sum(r.output_tokens for r in mine),
                        "cost_usd": cost / 1_000_000,
                        "cost_micros": cost,
                        "stop_reason": final.stop_reason,
                    },
                )
                return
            except providers.ProviderError as exc:
                usage_rows.append(usage(cand, started, status="error", error_code=exc.code))
                log.warning("ai_provider_error", provider=m.provider, model=m.id, code=exc.code)
                nxt = candidates[index + 1] if index + 1 < len(candidates) else None
                if exc.retryable and not emitted and nxt:
                    yield "fallback", {"from": m.id, "to": nxt.model.id, "reason": exc.code}
                    continue
                yield "error", {"code": exc.code, "message": str(exc)}
                return
    finally:
        await _record(user_id, org_id, usage_rows)


async def stream_chat(
    user_id: UUID,
    org_id: UUID,
    candidates: list[Candidate],
    system: str | None,
    messages: list[dict],
    max_tokens: int,
) -> AsyncIterator[str]:
    """Même flux que run_chat, au format Server-Sent Events."""
    async for name, data in run_chat(user_id, org_id, candidates, system, messages, max_tokens):
        data.pop("cost_micros", None)
        yield sse(name, data)


class ProviderFailed(AppError):
    status, code, title = 502, "ai_provider_error", "Le fournisseur IA n'a pas répondu"


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    cost_micros: int


async def complete(
    user_id: UUID,
    org_id: UUID,
    candidates: list[Candidate],
    system: str | None,
    messages: list[dict],
    max_tokens: int,
    context: UsageContext,
) -> Completion:
    """Appel sans flux (usage interne : choix d'agent, constructeur d'agent)."""
    parts: list[str] = []
    events = run_chat(user_id, org_id, candidates, system, messages, max_tokens, context)
    # aclosing : la consommation est enregistrée avant de rendre la main, pas plus tard
    async with aclosing(events):
        async for name, data in events:
            if name == "delta":
                parts.append(data["text"])
            elif name == "done":
                return Completion("".join(parts), data["model"], data["cost_micros"])
            elif name == "error":
                raise ProviderFailed(data["message"])
    raise ProviderFailed()
