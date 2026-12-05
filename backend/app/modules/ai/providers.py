"""Adaptateurs des fournisseurs d'IA. Tous les appels partent du serveur : aucune clé n'est
jamais envoyée au navigateur ni à l'application mobile.

- Anthropic : SDK officiel `anthropic`.
- OpenAI et Mistral : API Chat Completions en HTTP (même format de flux SSE pour les deux).
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass

import anthropic
import httpx

# Remplaçables dans les tests (transport HTTP simulé), jamais en production.
http_transport: httpx.AsyncBaseTransport | None = None
anthropic_http_client_factory = None

_TIMEOUT = 120.0


@dataclass
class TextDelta:
    text: str


@dataclass
class Final:
    input_tokens: int
    output_tokens: int
    stop_reason: str  # end_turn | max_tokens | refusal | ...
    served_model: str


Event = TextDelta | Final


class ProviderError(Exception):
    """Échec d'appel. `retryable` : une autre tentative (ou un autre fournisseur) peut réussir."""

    def __init__(self, code: str, message: str, retryable: bool) -> None:
        super().__init__(message)
        self.code, self.retryable = code, retryable


@dataclass(frozen=True)
class ChatRequest:
    model: str
    system: str | None
    messages: list[dict]  # [{"role": "user"|"assistant", "content": str}]
    max_tokens: int


# --- Anthropic ----------------------------------------------------------------------------

# Modèles acceptant le repli côté serveur en cas de refus (mode « default »).
_SERVER_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


async def stream_anthropic(api_key: str, req: ChatRequest) -> AsyncIterator[Event]:
    kwargs = {}
    if anthropic_http_client_factory is not None:
        kwargs["http_client"] = anthropic_http_client_factory()
    client = anthropic.AsyncAnthropic(api_key=api_key, timeout=_TIMEOUT, max_retries=1, **kwargs)
    params: dict = {"model": req.model, "max_tokens": req.max_tokens, "messages": req.messages}
    if req.system:
        params["system"] = req.system
    try:
        if req.model in _SERVER_FALLBACK_MODELS:
            ctx = client.beta.messages.stream(
                **params, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
            )
        else:
            ctx = client.messages.stream(**params)
        async with ctx as stream:
            async for text in stream.text_stream:
                yield TextDelta(text)
            final = await stream.get_final_message()
        yield Final(
            final.usage.input_tokens or 0,
            final.usage.output_tokens or 0,
            final.stop_reason or "end_turn",
            final.model or req.model,
        )
    except anthropic.AuthenticationError as exc:
        raise ProviderError("provider_auth", "Clé Anthropic refusée", False) from exc
    except anthropic.PermissionDeniedError as exc:
        raise ProviderError("provider_forbidden", "Accès refusé par Anthropic", False) from exc
    except anthropic.BadRequestError as exc:
        raise ProviderError("provider_bad_request", "Requête refusée par Anthropic", False) from exc
    except anthropic.RateLimitError as exc:
        raise ProviderError("provider_rate_limited", "Anthropic limite les appels", True) from exc
    except anthropic.APIStatusError as exc:
        retry = exc.status_code >= 500
        raise ProviderError("provider_error", f"Erreur Anthropic {exc.status_code}", retry) from exc
    except anthropic.APIConnectionError as exc:
        raise ProviderError("provider_unreachable", "Anthropic injoignable", True) from exc
    finally:
        await client.close()


# --- OpenAI et Mistral (Chat Completions) -------------------------------------------------

BASE_URLS = {"openai": "https://api.openai.com/v1", "mistral": "https://api.mistral.ai/v1"}
_FINISH = {"stop": "end_turn", "length": "max_tokens", "content_filter": "refusal"}


async def stream_chat_completions(
    provider: str, api_key: str, req: ChatRequest
) -> AsyncIterator[Event]:
    messages = ([{"role": "system", "content": req.system}] if req.system else []) + req.messages
    body: dict = {"model": req.model, "messages": messages, "stream": True}
    if provider == "openai":
        body["max_completion_tokens"] = req.max_tokens
        body["stream_options"] = {"include_usage": True}
    else:
        body["max_tokens"] = req.max_tokens
    name = "OpenAI" if provider == "openai" else "Mistral"
    usage: dict | None = None
    finish = "end_turn"
    served = req.model
    try:
        async with httpx.AsyncClient(
            base_url=BASE_URLS[provider], timeout=_TIMEOUT, transport=http_transport
        ) as client:
            async with client.stream(
                "POST",
                "/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {api_key}"},
            ) as resp:
                if resp.status_code >= 400:
                    await resp.aread()
                    raise _http_error(name, resp.status_code)
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    chunk = json.loads(data)
                    served = chunk.get("model") or served
                    if chunk.get("usage"):
                        usage = chunk["usage"]
                    for choice in chunk.get("choices") or []:
                        text = (choice.get("delta") or {}).get("content")
                        if text:
                            yield TextDelta(text)
                        if choice.get("finish_reason"):
                            finish = _FINISH.get(choice["finish_reason"], choice["finish_reason"])
    except httpx.HTTPError as exc:
        raise ProviderError("provider_unreachable", f"{name} injoignable", True) from exc
    except (json.JSONDecodeError, KeyError) as exc:
        raise ProviderError("provider_error", f"Réponse {name} illisible", True) from exc
    usage = usage or {}
    yield Final(
        int(usage.get("prompt_tokens") or 0),
        int(usage.get("completion_tokens") or 0),
        finish,
        served,
    )


def _http_error(name: str, status: int) -> ProviderError:
    if status in (401, 403):
        return ProviderError("provider_auth", f"Clé {name} refusée", False)
    if status == 429:
        return ProviderError("provider_rate_limited", f"{name} limite les appels", True)
    if status >= 500:
        return ProviderError("provider_error", f"Erreur {name} {status}", True)
    return ProviderError("provider_bad_request", f"Requête refusée par {name} ({status})", False)


def stream(provider: str, api_key: str, req: ChatRequest) -> AsyncIterator[Event]:
    if provider == "anthropic":
        return stream_anthropic(api_key, req)
    return stream_chat_completions(provider, api_key, req)
