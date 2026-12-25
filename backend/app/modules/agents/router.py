"""Routes : agents (/api/v1/agents) et conversations (/api/v1/conversations)."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.core import ratelimit
from app.core.errors import Forbidden
from app.db.session import set_tenant_context
from app.modules.agents import conversations as conv_service
from app.modules.agents import service, templates
from app.modules.agents.models import Agent, Conversation, Message
from app.modules.agents.schemas import (
    AgentCreate,
    AgentDraft,
    AgentOut,
    AgentRef,
    AgentUpdate,
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    DraftIn,
    InstructionVersionOut,
    MessageIn,
    MessageOut,
    TemplateOut,
)
from app.modules.ai import service as ai
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentPrincipal, Principal, TenantSession
from app.modules.connectors import tools as connector_tools
from app.modules.organizations.models import ROLE_ORG_ADMIN

router = APIRouter(prefix="/api/v1/agents", tags=["Agents"])
conversations_router = APIRouter(prefix="/api/v1/conversations", tags=["Assistant"])


def _usd(micros: int | None) -> float | None:
    return None if micros is None else round(micros / 1_000_000, 6)


def _micros(usd: float | None) -> int | None:
    return None if usd is None else round(usd * 1_000_000)


def _can_edit(principal: Principal, agent: Agent) -> None:
    """Les agents sont partagés dans l'organisation : les modifier est réservé à leur
    créateur et aux administrateurs."""
    if principal.role != ROLE_ORG_ADMIN and agent.owner_id != principal.user_id:
        raise Forbidden("Seuls le créateur de l'agent et les administrateurs peuvent le modifier")


async def _agent_out(session, principal: Principal, agent_list: list[Agent]) -> list[AgentOut]:
    instr = await service.latest_instructions(session, [a.id for a in agent_list])
    spent = await service.month_spent_by_agent(session, principal.org_id)
    return [
        AgentOut(
            id=a.id,
            template_code=a.template_code,
            name=a.name,
            avatar=a.avatar,
            description=a.description,
            domain=a.domain,
            instructions=instr[a.id].content if a.id in instr else "",
            instructions_version=instr[a.id].version if a.id in instr else 0,
            model_id=a.model_id,
            autonomy_level=a.autonomy_level,
            monthly_budget_usd=_usd(a.monthly_budget_micros),
            month_spent_usd=_usd(spent.get(a.id, 0)) or 0.0,
            is_active=a.is_active,
            created_at=a.created_at,
            updated_at=a.updated_at,
        )
        for a in agent_list
    ]


@router.get("/templates", response_model=list[TemplateOut])
async def list_templates(principal: CurrentPrincipal) -> list[TemplateOut]:
    return [
        TemplateOut(
            code=t.code,
            name=t.name,
            avatar=t.avatar,
            domain=t.domain,
            description=t.description,
            instructions=t.instructions,
            autonomy_level=t.autonomy_level,
        )
        for t in templates.TEMPLATES
    ]


@router.get("", response_model=list[AgentOut])
async def list_agents(principal: CurrentPrincipal, session: TenantSession) -> list[AgentOut]:
    await service.ensure_default_agents(session, principal.org_id, principal.user_id)
    agent_list = await service.list_agents(session, principal.org_id)
    return await _agent_out(session, principal, agent_list)


@router.post("", response_model=AgentOut, status_code=201)
async def create_agent(
    body: AgentCreate, principal: CurrentPrincipal, session: TenantSession
) -> AgentOut:
    if body.template_code is not None and body.template_code not in templates.BY_CODE:
        body.template_code = None
    agent = await service.create_agent(
        session,
        principal.org_id,
        principal.user_id,
        name=body.name,
        avatar=body.avatar,
        description=body.description,
        domain=body.domain,
        instructions=body.instructions,
        model_id=body.model_id,
        autonomy_level=body.autonomy_level,
        monthly_budget_micros=_micros(body.monthly_budget_usd),
        template_code=body.template_code,
    )
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="agent.created",
        target=str(agent.id),
        metadata={"name": agent.name, "template": agent.template_code},
    )
    await session.refresh(agent)
    return (await _agent_out(session, principal, [agent]))[0]


@router.post("/draft", response_model=AgentDraft)
async def draft_agent(
    body: DraftIn, principal: CurrentPrincipal, session: TenantSession
) -> AgentDraft:
    """Constructeur en langage naturel : propose une configuration, sans rien créer."""
    await ratelimit.hit(f"agent-draft:user:{principal.user_id}", 10, 60)
    return await service.draft_agent(session, principal.org_id, principal.user_id, body.description)


@router.get("/{agent_id}", response_model=AgentOut)
async def get_agent(agent_id: UUID, principal: CurrentPrincipal, session: TenantSession):
    return (await _agent_out(session, principal, [await service.get_agent(session, agent_id)]))[0]


@router.patch("/{agent_id}", response_model=AgentOut)
async def update_agent(
    agent_id: UUID, body: AgentUpdate, principal: CurrentPrincipal, session: TenantSession
) -> AgentOut:
    agent = await service.get_agent(session, agent_id)
    _can_edit(principal, agent)
    changes = body.model_dump(exclude_unset=True, exclude={"instructions", "clear_budget"})
    for field in ("name", "avatar", "description", "domain", "autonomy_level", "is_active"):
        if changes.get(field) is not None:
            setattr(agent, field, changes[field])
    if "model_id" in changes:
        agent.model_id = service.check_model(changes["model_id"])
    if body.clear_budget:
        agent.monthly_budget_micros = None
    elif body.monthly_budget_usd is not None:
        agent.monthly_budget_micros = _micros(body.monthly_budget_usd)
    version = None
    if body.instructions is not None:
        version = await service.update_instructions(
            session, agent, body.instructions, principal.user_id
        )
    agent.updated_at = datetime.now(UTC)
    await session.flush()
    meta = {k: v for k, v in changes.items() if k != "description"}
    if version:
        meta["instructions_version"] = version
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="agent.updated",
        target=str(agent.id),
        metadata=meta,
    )
    await session.refresh(agent)
    return (await _agent_out(session, principal, [agent]))[0]


@router.delete("/{agent_id}", status_code=204)
async def delete_agent(agent_id: UUID, principal: CurrentPrincipal, session: TenantSession):
    agent = await service.get_agent(session, agent_id)
    _can_edit(principal, agent)
    await audit.record(
        session,
        organization_id=principal.org_id,
        actor_id=principal.user_id,
        action="agent.deleted",
        target=str(agent.id),
        metadata={"name": agent.name},
    )
    await session.delete(agent)


@router.get("/{agent_id}/instructions", response_model=list[InstructionVersionOut])
async def agent_instructions(agent_id: UUID, principal: CurrentPrincipal, session: TenantSession):
    await service.get_agent(session, agent_id)
    return [
        InstructionVersionOut(version=r.version, content=r.content, created_at=r.created_at)
        for r in await service.instruction_history(session, agent_id)
    ]


# --- Conversations ---------------------------------------------------------------------------


def _ref(agent: Agent | None) -> AgentRef | None:
    return AgentRef(id=agent.id, name=agent.name, avatar=agent.avatar) if agent else None


async def _agents_by_id(session, ids) -> dict[UUID, Agent]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {a.id: a for a in await session.scalars(select(Agent).where(Agent.id.in_(ids)))}


def _conv_out(conv: Conversation, agents_map: dict[UUID, Agent]) -> ConversationOut:
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        agent=_ref(agents_map.get(conv.agent_id)) if conv.agent_id else None,
        archived=conv.archived_at is not None,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def _msg_out(m: Message, agents_map: dict[UUID, Agent]) -> MessageOut:
    return MessageOut(
        id=m.id,
        role=m.role,  # type: ignore[arg-type]
        content=m.content,
        agent=_ref(agents_map.get(m.agent_id)) if m.agent_id else None,
        model=m.model,
        cost_usd=_usd(m.cost_micros) or 0.0,
        status=m.status,  # type: ignore[arg-type]
        error_code=m.error_code,
        created_at=m.created_at,
    )


@conversations_router.get("", response_model=list[ConversationOut])
async def list_conversations(
    principal: CurrentPrincipal, session: TenantSession, archived: bool = False
) -> list[ConversationOut]:
    query = select(Conversation).where(Conversation.user_id == principal.user_id)
    query = query.where(
        Conversation.archived_at.is_not(None) if archived else Conversation.archived_at.is_(None)
    )
    rows = list((await session.scalars(query.order_by(Conversation.updated_at.desc()))).all())
    agents_map = await _agents_by_id(session, [c.agent_id for c in rows])
    return [_conv_out(c, agents_map) for c in rows]


async def _active_agent(session, agent_id: UUID) -> Agent:
    agent = await service.get_agent(session, agent_id)
    if not agent.is_active:
        raise service.AgentInactive(f"L'agent « {agent.name} » est désactivé.")
    return agent


@conversations_router.post("", response_model=ConversationOut, status_code=201)
async def create_conversation(
    body: ConversationCreate, principal: CurrentPrincipal, session: TenantSession
) -> ConversationOut:
    agent = await _active_agent(session, body.agent_id) if body.agent_id else None
    conv = Conversation(
        organization_id=principal.org_id,
        user_id=principal.user_id,
        agent_id=agent.id if agent else None,
        title=body.title or "Nouvelle conversation",
    )
    session.add(conv)
    await session.flush()
    await session.refresh(conv)
    return _conv_out(conv, {agent.id: agent} if agent else {})


@conversations_router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: UUID, principal: CurrentPrincipal, session: TenantSession
) -> ConversationDetail:
    conv = await conv_service.get_conversation(session, conversation_id)
    messages = await conv_service.list_messages(session, conv.id)
    agents_map = await _agents_by_id(session, [conv.agent_id] + [m.agent_id for m in messages])
    return ConversationDetail(
        **_conv_out(conv, agents_map).model_dump(),
        messages=[_msg_out(m, agents_map) for m in messages],
    )


@conversations_router.patch("/{conversation_id}", response_model=ConversationOut)
async def update_conversation(
    conversation_id: UUID,
    body: ConversationUpdate,
    principal: CurrentPrincipal,
    session: TenantSession,
) -> ConversationOut:
    conv = await conv_service.get_conversation(session, conversation_id)
    if body.title is not None:
        conv.title = body.title.strip() or conv.title
    if body.archived is not None:
        conv.archived_at = datetime.now(UTC) if body.archived else None
    if body.auto_agent:
        conv.agent_id = None
    elif body.agent_id is not None:
        conv.agent_id = (await _active_agent(session, body.agent_id)).id
    await session.flush()
    await session.refresh(conv)
    return _conv_out(conv, await _agents_by_id(session, [conv.agent_id]))


@conversations_router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID, principal: CurrentPrincipal, session: TenantSession
) -> None:
    await session.delete(await conv_service.get_conversation(session, conversation_id))


@conversations_router.post(
    "/{conversation_id}/messages",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def send_message(
    conversation_id: UUID, body: MessageIn, principal: CurrentPrincipal, session: TenantSession
) -> StreamingResponse:
    """Envoie un message et reçoit la réponse en flux (Server-Sent Events) : `agent` (agent
    qui répond), `start`, `tool` (outil consulté), `delta`, `fallback`, `done` ou `error`."""
    await ratelimit.hit(f"ai-chat:user:{principal.user_id}", 30, 60)
    conv = await conv_service.get_conversation(session, conversation_id)
    content = body.content.strip()

    # 1. Agent qui répond : celui du message, sinon celui de la conversation, sinon automatique
    if body.agent_id:
        route = conv_service.Route(await _active_agent(session, body.agent_id), False, "manual")
    elif conv.agent_id:
        agent = await _active_agent(session, conv.agent_id)
        route = conv_service.Route(agent, False, "conversation")
    else:
        await service.ensure_default_agents(session, principal.org_id, principal.user_id)
        active = [a for a in await service.list_agents(session, principal.org_id) if a.is_active]
        if not active:
            raise service.AgentInactive("Aucun agent actif : activez ou créez un agent.")
        await session.commit()  # ne pas garder de transaction ouverte pendant l'appel au modèle
        await set_tenant_context(session, principal.user_id, principal.org_id)
        route = await conv_service.choose_agent(
            session, principal.user_id, principal.org_id, active, content
        )
    agent = route.agent

    # 2. Modèle, clés et budgets (organisation et agent) vérifiés avant d'écrire quoi que ce soit
    candidates = await ai.plan_chat(
        session,
        principal.org_id,
        agent.model_id,
        agent_id=agent.id,
        agent_budget_micros=agent.monthly_budget_micros,
    )
    instructions = (await service.latest_instructions(session, [agent.id])).get(agent.id)
    history = conv_service.history_for_model(
        await conv_service.list_messages(session, conv.id), content
    )

    tools = await connector_tools.for_user(session, principal.user_id, principal.org_id)

    # 3. Message de l'utilisateur enregistré avant la réponse
    session.add(
        Message(
            organization_id=principal.org_id,
            user_id=principal.user_id,
            conversation_id=conv.id,
            role="user",
            content=content,
        )
    )
    if conv.title == "Nouvelle conversation":
        conv.title = conv_service.title_from(content)
    conv.updated_at = datetime.now(UTC)
    await session.commit()

    turn = conv_service.Turn(
        user_id=principal.user_id,
        org_id=principal.org_id,
        conversation_id=conv.id,
        route=route,
        candidates=candidates,
        system=service.system_prompt(
            agent,
            instructions.content if instructions else "",
            tools.prompt() if tools else None,
        ),
        history=history,
        tools=tools,
    )
    return StreamingResponse(
        conv_service.stream_answer(turn),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
