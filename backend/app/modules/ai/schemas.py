from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Provider = Literal["anthropic", "openai", "mistral"]


class ModelOut(BaseModel):
    id: str
    provider: Provider
    provider_label: str
    label: str
    tier: str
    input_usd_per_mtok: float
    output_usd_per_mtok: float
    price_verified: bool
    # Une clé (plateforme ou organisation) est configurée pour ce fournisseur
    available: bool


class SettingsOut(BaseModel):
    monthly_budget_usd: float
    default_model: str
    fallback_enabled: bool


class SettingsIn(BaseModel):
    monthly_budget_usd: float | None = Field(default=None, ge=0, le=100_000)
    default_model: str | None = None
    fallback_enabled: bool | None = None


class KeyIn(BaseModel):
    api_key: str = Field(min_length=20, max_length=400)


class KeyOut(BaseModel):
    provider: Provider
    last4: str
    created_at: datetime


class ModelUsage(BaseModel):
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float


class UsageOut(BaseModel):
    month: str  # AAAA-MM (UTC)
    spent_usd: float
    budget_usd: float
    remaining_usd: float
    calls: int
    errors: int
    by_model: list[ModelUsage]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=100_000)


class ChatIn(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=200)
    model: str | None = None
    system: str | None = Field(default=None, max_length=20_000)
    max_tokens: int = Field(default=4096, ge=1, le=64_000)
