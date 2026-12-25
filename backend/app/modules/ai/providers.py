"""Adaptateurs des fournisseurs d'IA. Tous les appels partent du serveur : aucune clé n'est
jamais envoyée au navigateur ni à l'application mobile.

- Anthropic : SDK officiel `anthropic`.
- OpenAI et Mistral : API Chat Completions en HTTP (même format de flux SSE pour les deux).
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import anthropic
import httpx

# Remplaçables dans les tests (transport HTTP simulé), jamais en production.
http_transport: httpx.AsyncBaseTransport | None = None
anthropic_http_client_factory = None

_TIMEOUT = 120.0


@dataclass
class TextDelta:
    text: str


@dataclass(frozen=True)
class ToolSpec:
    """Outil proposé au modèle, dans un format neutre."""

    name: str
    description: str
    schema: dict


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict | None  # None : paramètres illisibles


@dataclass
class Final:
    input_tokens: int
    output_tokens: int
    stop_reason: str  # end_turn | max_tokens | refusal | tool_use | ...
    served_model: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    # Message de l'assistant au format du fournisseur, à renvoyer avec les résultats d'outils
    assistant_message: dict | None = None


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
    messages: list[dict]  # {"role": "user"|"assistant", "content": str}, puis tours d'outils
    max_tokens: int
    tools: tuple[ToolSpec, ...] = ()
    allow_tools: bool = True  # False : les outils restent déclarés, mais le modèle doit conclure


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
    if req.tools:
        params["tools"] = [
            {"name": t.name, "description": t.description, "input_schema": t.schema}
            for t in req.tools
        ]
        params["tool_choice"] = {"type": "auto" if req.allow_tools else "none"}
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
            *_anthropic_tools(final),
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


def _anthropic_tools(final) -> tuple[list[ToolCall], dict | None]:
    """Appels d'outils et message à renvoyer tel quel (blocs de réflexion compris)."""
    if final.stop_reason != "tool_use":  # tout autre arrêt peut laisser un appel incomplet
        return [], None
    content = list(final.content)
    # Après un repli en cours de réponse, les blocs internes du modèle qui a refusé ne sont pas
    # renvoyés ; le bloc « fallback » garde sa place.
    last = max((i for i, b in enumerate(content) if b.type == "fallback"), default=-1)
    dropped = {"thinking", "redacted_thinking", "tool_use"}
    content = [b for i, b in enumerate(content) if i >= last or b.type not in dropped]
    calls = [
        ToolCall(b.id, b.name, b.input if isinstance(b.input, dict) else None)
        for b in content
        if b.type == "tool_use"
    ]
    return calls, {"role": "assistant", "content": content}


def tool_result_messages(provider: str, results: list[tuple[ToolCall, str, bool]]) -> list[dict]:
    """Résultats d'outils (appel, contenu, erreur) au format du fournisseur."""
    if provider == "anthropic":
        return [
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": call.id,
                        "content": content,
                        "is_error": is_error,
                    }
                    for call, content, is_error in results
                ],
            }
        ]
    return [
        {
            "role": "tool",
            "tool_call_id": call.id,
            "content": f"Erreur : {content}" if is_error else content,
        }
        for call, content, is_error in results
    ]


# --- OpenAI et Mistral (Chat Completions) -------------------------------------------------

BASE_URLS = {"openai": "https://api.openai.com/v1", "mistral": "https://api.mistral.ai/v1"}
_FINISH = {
    "stop": "end_turn",
    "length": "max_tokens",
    "content_filter": "refusal",
    "tool_calls": "tool_use",
}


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
    if req.tools:
        body["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.schema,
                },
            }
            for t in req.tools
        ]
        body["tool_choice"] = "auto" if req.allow_tools else "none"
    name = "OpenAI" if provider == "openai" else "Mistral"
    text_parts: list[str] = []
    pending: dict[int, dict[str, str]] = {}  # appels d'outils reçus par morceaux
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
                        delta = choice.get("delta") or {}
                        text = delta.get("content")
                        if text:
                            text_parts.append(text)
                            yield TextDelta(text)
                        for i, part in enumerate(delta.get("tool_calls") or []):
                            call = pending.setdefault(
                                part.get("index", i), {"id": "", "name": "", "arguments": ""}
                            )
                            function = part.get("function") or {}
                            call["id"] = part.get("id") or call["id"]
                            call["name"] = function.get("name") or call["name"]
                            call["arguments"] += function.get("arguments") or ""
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
        *_chat_completion_tools(finish, "".join(text_parts), [pending[i] for i in sorted(pending)]),
    )


def _chat_completion_tools(
    finish: str, text: str, raw: list[dict[str, str]]
) -> tuple[list[ToolCall], dict | None]:
    if finish != "tool_use" or not raw:
        return [], None
    calls = []
    for c in raw:
        try:
            args = json.loads(c["arguments"] or "{}")
        except json.JSONDecodeError:
            args = None
        calls.append(ToolCall(c["id"], c["name"], args if isinstance(args, dict) else None))
    message = {
        "role": "assistant",
        "content": text or None,
        "tool_calls": [
            {
                "id": c["id"],
                "type": "function",
                "function": {"name": c["name"], "arguments": c["arguments"] or "{}"},
            }
            for c in raw
        ],
    }
    return calls, message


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
