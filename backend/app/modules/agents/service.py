"""Agents : installation des préconfigurés, création, modification, instructions versionnées,
constructeur en langage naturel."""

import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFound
from app.modules.agents import templates
from app.modules.agents.models import Agent, AgentInstruction
from app.modules.agents.schemas import AgentDraft
from app.modules.ai import catalog
from app.modules.ai import service as ai
from app.modules.ai.models import AiUsage
from app.modules.organizations.models import Organization


class AgentInactive(AppError):
    status, code, title = 409, "agent_inactive", "Agent désactivé"


class BuilderFailed(AppError):
    status, code, title = 502, "agent_builder_failed", "Configuration non générée"


def check_model(model_id: str | None) -> str | None:
    if model_id and model_id not in catalog.BY_ID:
        raise ai.UnknownModel(f"Modèle inconnu : {model_id}")
    return model_id or None


async def _add_instructions(
    session: AsyncSession, agent: Agent, content: str, user_id: UUID | None
) -> int:
    current = await session.scalar(
        select(func.max(AgentInstruction.version)).where(AgentInstruction.agent_id == agent.id)
    )
    version = (current or 0) + 1
    session.add(
        AgentInstruction(
            organization_id=agent.organization_id,
            agent_id=agent.id,
            version=version,
            content=content,
            created_by=user_id,
        )
    )
    await session.flush()
    return version


async def create_agent(
    session: AsyncSession,
    org_id: UUID,
    user_id: UUID | None,
    *,
    name: str,
    avatar: str,
    description: str,
    domain: str,
    instructions: str,
    model_id: str | None = None,
    autonomy_level: int = 2,
    monthly_budget_micros: int | None = None,
    template_code: str | None = None,
) -> Agent:
    agent = Agent(
        organization_id=org_id,
        owner_id=user_id,
        template_code=template_code,
        name=name,
        avatar=avatar,
        description=description,
        domain=domain,
        model_id=check_model(model_id),
        autonomy_level=autonomy_level,
        monthly_budget_micros=monthly_budget_micros,
        is_active=True,
    )
    session.add(agent)
    await session.flush()
    await _add_instructions(session, agent, instructions, user_id)
    return agent


async def ensure_default_agents(session: AsyncSession, org_id: UUID, user_id: UUID) -> None:
    """Installe les 12 agents préconfigurés une seule fois par organisation (un agent
    supprimé par l'utilisateur ne revient pas)."""
    org = await session.scalar(
        select(Organization).where(Organization.id == org_id).with_for_update()
    )
    if org is None or org.agents_seeded_at is not None:
        return
    for t in templates.TEMPLATES:
        await create_agent(
            session,
            org_id,
            user_id,
            name=t.name,
            avatar=t.avatar,
            description=t.description,
            domain=t.domain,
            instructions=t.instructions,
            autonomy_level=t.autonomy_level,
            template_code=t.code,
        )
    org.agents_seeded_at = datetime.now(UTC)
    await session.flush()


async def list_agents(session: AsyncSession, org_id: UUID) -> list[Agent]:
    return list(
        (
            await session.scalars(
                select(Agent).where(Agent.organization_id == org_id).order_by(Agent.created_at)
            )
        ).all()
    )


async def get_agent(session: AsyncSession, agent_id: UUID) -> Agent:
    agent = await session.get(Agent, agent_id)
    if agent is None:  # la RLS masque les agents des autres organisations
        raise NotFound("Agent introuvable")
    return agent


async def latest_instructions(
    session: AsyncSession, agent_ids: list[UUID]
) -> dict[UUID, AgentInstruction]:
    if not agent_ids:
        return {}
    rows = await session.scalars(
        select(AgentInstruction)
        .where(AgentInstruction.agent_id.in_(agent_ids))
        .ext(distinct_on(AgentInstruction.agent_id))
        .order_by(AgentInstruction.agent_id, AgentInstruction.version.desc())
    )
    return {r.agent_id: r for r in rows}


async def instruction_history(session: AsyncSession, agent_id: UUID) -> list[AgentInstruction]:
    return list(
        (
            await session.scalars(
                select(AgentInstruction)
                .where(AgentInstruction.agent_id == agent_id)
                .order_by(AgentInstruction.version.desc())
            )
        ).all()
    )


async def month_spent_by_agent(session: AsyncSession, org_id: UUID) -> dict[UUID, int]:
    rows = await session.execute(
        select(AiUsage.agent_id, func.sum(AiUsage.cost_micros))
        .where(
            AiUsage.organization_id == org_id,
            AiUsage.agent_id.is_not(None),
            AiUsage.created_at >= ai.month_start(),
        )
        .group_by(AiUsage.agent_id)
    )
    return {r[0]: int(r[1] or 0) for r in rows}


async def update_instructions(
    session: AsyncSession, agent: Agent, content: str, user_id: UUID
) -> int | None:
    """Ajoute une version seulement si le texte change."""
    current = (await latest_instructions(session, [agent.id])).get(agent.id)
    if current is not None and current.content == content:
        return None
    return await _add_instructions(session, agent, content, user_id)


def system_prompt(agent: Agent, instructions: str, access: str | None = None) -> str:
    """`access` décrit les comptes connectés ; sans lui, l'agent sait qu'il n'en a aucun."""
    role = f"Ton rôle : {agent.name}"
    if agent.domain:
        role += f" (domaine : {agent.domain})"
    return f"{templates.platform_rules(access)}\n\n{role}.\n\n{instructions}"


# --- Constructeur en langage naturel -------------------------------------------------------

_BUILDER_SYSTEM = templates.BUILDER_SYSTEM


def parse_draft(text: str) -> AgentDraft:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise BuilderFailed("La réponse du modèle ne contenait pas de configuration exploitable.")
    try:
        data = json.loads(text[start : end + 1])
        if isinstance(data.get("autonomy_level"), str):
            data["autonomy_level"] = int(data["autonomy_level"])
        data["name"] = str(data.get("name", ""))[:80]
        data["description"] = str(data.get("description", ""))[:400]
        data["domain"] = str(data.get("domain", ""))[:120]
        data["avatar"] = str(data.get("avatar") or "🤖")[:16]
        data["needs_later"] = [str(x)[:120] for x in data.get("needs_later") or []][:10]
        return AgentDraft.model_validate(data)
    except (ValueError, TypeError, AttributeError) as exc:
        raise BuilderFailed(
            "La configuration proposée par le modèle était incomplète. Réessayez."
        ) from exc


async def draft_agent(
    session: AsyncSession, org_id: UUID, user_id: UUID, description: str
) -> AgentDraft:
    candidates = await ai.plan_chat(session, org_id, None)
    await session.commit()
    result = await ai.complete(
        user_id,
        org_id,
        candidates,
        _BUILDER_SYSTEM,
        [{"role": "user", "content": f"<description>\n{description}\n</description>"}],
        2000,
        ai.UsageContext(purpose="agent_builder"),
    )
    return parse_draft(result.text)
