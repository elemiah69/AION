"""Schémas d'entrée et de sortie : agents, conversations, messages."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

Autonomy = Literal[1, 2, 3, 4]


class TemplateOut(BaseModel):
    code: str
    name: str
    avatar: str
    domain: str
    description: str
    instructions: str
    autonomy_level: int


class AgentOut(BaseModel):
    id: UUID
    template_code: str | None
    name: str
    avatar: str
    description: str
    domain: str
    instructions: str
    instructions_version: int
    model_id: str | None
    autonomy_level: int
    monthly_budget_usd: float | None
    month_spent_usd: float
    is_active: bool
    created_at: datetime
    updated_at: datetime


def _clean(value: str | None) -> str | None:
    return value.strip() if isinstance(value, str) else value


class AgentFields(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    avatar: str = Field(default="🤖", min_length=1, max_length=16)
    description: str = Field(default="", max_length=400)
    domain: str = Field(default="", max_length=120)
    instructions: str = Field(min_length=1, max_length=20_000)
    model_id: str | None = Field(default=None, max_length=80)
    autonomy_level: Autonomy = 2
    monthly_budget_usd: float | None = Field(default=None, ge=0, le=100_000)

    _strip = field_validator("name", "description", "domain", "instructions", mode="before")(_clean)


class AgentCreate(AgentFields):
    template_code: str | None = Field(default=None, max_length=40)


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    avatar: str | None = Field(default=None, min_length=1, max_length=16)
    description: str | None = Field(default=None, max_length=400)
    domain: str | None = Field(default=None, max_length=120)
    instructions: str | None = Field(default=None, min_length=1, max_length=20_000)
    # Chaîne vide = revenir au modèle par défaut de l'organisation
    model_id: str | None = Field(default=None, max_length=80)
    autonomy_level: Autonomy | None = None
    monthly_budget_usd: float | None = Field(default=None, ge=0, le=100_000)
    clear_budget: bool = False
    is_active: bool | None = None

    _strip = field_validator("name", "description", "domain", "instructions", mode="before")(_clean)


class InstructionVersionOut(BaseModel):
    version: int
    content: str
    created_at: datetime


class DraftIn(BaseModel):
    description: str = Field(min_length=10, max_length=4000)


class AgentDraft(BaseModel):
    """Configuration proposée par le constructeur ; rien n'est créé avant validation."""

    name: str = Field(min_length=1, max_length=80)
    avatar: str = Field(default="🤖", max_length=16)
    description: str = Field(default="", max_length=400)
    domain: str = Field(default="", max_length=120)
    instructions: str = Field(min_length=1, max_length=20_000)
    autonomy_level: Autonomy = 2
    # Ce que l'agent ne pourra faire qu'une fois les connecteurs disponibles (sprint 5 et suivants)
    needs_later: list[str] = Field(default_factory=list, max_length=10)


class ConversationCreate(BaseModel):
    agent_id: UUID | None = None  # nul = choix automatique
    title: str | None = Field(default=None, max_length=120)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    archived: bool | None = None
    agent_id: UUID | None = None
    auto_agent: bool = False  # True = repasser en choix automatique


class AgentRef(BaseModel):
    id: UUID
    name: str
    avatar: str


class ConversationOut(BaseModel):
    id: UUID
    title: str
    agent: AgentRef | None
    archived: bool
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    agent: AgentRef | None
    model: str | None
    cost_usd: float
    status: Literal["ok", "error", "interrupted"]
    error_code: str | None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    # Pour ce message seulement ; sinon l'agent de la conversation ou le choix automatique
    agent_id: UUID | None = None
