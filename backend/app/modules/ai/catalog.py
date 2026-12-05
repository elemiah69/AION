"""Catalogue des modèles proposés par la passerelle IA, avec leurs tarifs.

Prix en dollars US par million de jetons (les fournisseurs facturent en USD).
- `price_verified=True` : tarif relevé sur la documentation officielle du fournisseur.
- `price_verified=False` : tarif relevé sur une source tierce (décembre 2026), à confirmer sur la
  page officielle avant toute facturation client. L'API l'indique (`price_verified`).
Les fournisseurs changent leurs tarifs : ce fichier est la seule source à mettre à jour.
"""

import math
from dataclasses import dataclass
from decimal import Decimal

PROVIDERS = ("anthropic", "openai", "mistral")
PROVIDER_LABELS = {"anthropic": "Anthropic", "openai": "OpenAI", "mistral": "Mistral AI"}


@dataclass(frozen=True)
class ModelInfo:
    id: str
    provider: str
    label: str
    tier: str  # premium | standard | rapide
    input_per_mtok: Decimal
    output_per_mtok: Decimal
    price_verified: bool


def _m(id_: str, provider: str, label: str, tier: str, inp: str, out: str, verified: bool):
    return ModelInfo(id_, provider, label, tier, Decimal(inp), Decimal(out), verified)


# id, fournisseur, nom, gamme, prix entrée, prix sortie ($/M jetons), tarif vérifié
MODELS: tuple[ModelInfo, ...] = (
    _m("claude-opus-5-5", "anthropic", "Claude Opus 5.5", "premium", "4", "20", True),
    _m("claude-sonnet-5-5", "anthropic", "Claude Sonnet 5.5", "standard", "2", "10", True),
    _m("claude-haiku-5-5", "anthropic", "Claude Haiku 5.5", "rapide", "0.10", "0.50", True),
    _m("gpt-6.2-astra", "openai", "GPT-6.2 Astra", "premium", "8", "40", False),
    _m("gpt-6.2-sol", "openai", "GPT-6.2 Sol", "standard", "2", "10", False),
    _m("gpt-6-luna", "openai", "GPT-6 Luna", "rapide", "0.10", "0.50", False),
    _m("mistral-large-latest", "mistral", "Mistral Large", "premium", "0.50", "1.50", False),
    _m("mistral-medium-latest", "mistral", "Mistral Medium", "standard", "0.40", "2", False),
    _m("mistral-small-latest", "mistral", "Mistral Small", "rapide", "0.15", "0.60", False),
)

BY_ID = {m.id: m for m in MODELS}
DEFAULT_MODEL = "claude-opus-5-5"


def cost_micros(model: ModelInfo, input_tokens: int, output_tokens: int) -> int:
    """Coût en micro-dollars (1 $ = 1 000 000), arrondi au micro-dollar supérieur."""
    dollars_x_million = input_tokens * model.input_per_mtok + output_tokens * model.output_per_mtok
    return math.ceil(dollars_x_million)


def fallback_chain(model: ModelInfo) -> list[ModelInfo]:
    """Modèles de repli : même gamme, autres fournisseurs, dans l'ordre de PROVIDERS."""
    return [m for m in MODELS if m.tier == model.tier and m.provider != model.provider]
