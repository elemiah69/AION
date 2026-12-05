"""Passerelle IA : clés, budget, flux, repli et consommation.

Les fournisseurs sont simulés au niveau HTTP (aucun appel réseau, aucune vraie clé). Ces tests
valident notre code (format des requêtes envoyées, lecture des flux, coûts, repli, isolation),
pas la disponibilité réelle des fournisseurs, qui sera vérifiée avec de vraies clés.
"""

import json
from uuid import UUID

import anthropic
import httpx
import httpx2
import pytest

from app.core.config import get_settings
from app.modules.ai import providers

ORG_KEY = "sk-ant-org-0000000000000000000000-ABCD"


def _sse(events: list[tuple[str, dict]]) -> bytes:
    return "".join(f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in events).encode()


def anthropic_ok(text_parts=("Bonjour", " Arnaud"), input_tokens=12, output_tokens=5):
    events = [
        (
            "message_start",
            {
                "type": "message_start",
                "message": {
                    "id": "msg_test",
                    "type": "message",
                    "role": "assistant",
                    "model": "claude-opus-5-5",
                    "content": [],
                    "stop_reason": None,
                    "stop_sequence": None,
                    "usage": {"input_tokens": input_tokens, "output_tokens": 1},
                },
            },
        ),
        (
            "content_block_start",
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
        ),
    ]
    for part in text_parts:
        events.append(
            (
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "text_delta", "text": part},
                },
            )
        )
    events += [
        ("content_block_stop", {"type": "content_block_stop", "index": 0}),
        (
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                "usage": {"output_tokens": output_tokens},
            },
        ),
        ("message_stop", {"type": "message_stop"}),
    ]
    return _sse(events)


def openai_ok(model="gpt-6.2-astra"):
    chunks = [
        {"id": "c1", "model": model, "choices": [{"index": 0, "delta": {"content": "Salut"}}]},
        {
            "id": "c1",
            "model": model,
            "choices": [{"index": 0, "delta": {"content": " !"}, "finish_reason": "stop"}],
        },
        {
            "id": "c1",
            "model": model,
            "choices": [],
            "usage": {"prompt_tokens": 20, "completion_tokens": 3, "total_tokens": 23},
        },
    ]
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return body.encode()


class Recorder:
    def __init__(self):
        self.anthropic: list = []
        self.openai: list = []


@pytest.fixture
def fake_providers(monkeypatch):
    """Installe des fournisseurs simulés ; chaque test règle les réponses via `responses`."""
    rec = Recorder()
    responses = {"anthropic": lambda: (200, anthropic_ok()), "openai": lambda: (200, openai_ok())}

    def anthropic_handler(request: httpx2.Request) -> httpx2.Response:
        rec.anthropic.append(request)
        status, body = responses["anthropic"]()
        headers = {"content-type": "text/event-stream" if status == 200 else "application/json"}
        return httpx2.Response(status, content=body, headers=headers)

    def openai_handler(request: httpx.Request) -> httpx.Response:
        rec.openai.append(request)
        status, body = responses["openai"]()
        return httpx.Response(status, content=body, headers={"content-type": "text/event-stream"})

    monkeypatch.setattr(
        providers,
        "anthropic_http_client_factory",
        lambda: anthropic.DefaultAsyncHttpxClient(
            transport=httpx2.MockTransport(anthropic_handler)
        ),
    )
    monkeypatch.setattr(providers, "http_transport", httpx.MockTransport(openai_handler))
    return rec, responses


def events_of(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


async def _chat(client, user, **body):
    payload = {"messages": [{"role": "user", "content": "Bonjour"}], **body}
    return await client.post("/api/v1/ai/chat", json=payload, headers=user["headers"])


async def test_models_show_honest_availability(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "")
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "")
    monkeypatch.setattr(get_settings(), "mistral_api_key", "")
    user = await make_user()
    models = (await client.get("/api/v1/ai/models", headers=user["headers"])).json()
    assert {m["provider"] for m in models} == {"anthropic", "openai", "mistral"}
    assert not any(m["available"] for m in models)
    opus = next(m for m in models if m["id"] == "claude-opus-5-5")
    assert opus["price_verified"] is True and opus["input_usd_per_mtok"] == 4.0

    r = await _chat(client, user)
    assert r.status_code == 409 and r.json()["code"] == "ai_provider_not_configured"


async def test_org_key_is_encrypted_and_used(client, make_user, fake_providers):
    rec, _ = fake_providers
    user = await make_user()
    r = await client.put(
        "/api/v1/ai/keys/anthropic", json={"api_key": ORG_KEY}, headers=user["headers"]
    )
    assert r.status_code == 200 and r.json()["last4"] == "ABCD"
    listed = (await client.get("/api/v1/ai/keys", headers=user["headers"])).json()
    assert listed == [{**listed[0], "provider": "anthropic", "last4": "ABCD"}]
    assert ORG_KEY not in json.dumps(listed)

    # En base : chiffrée, jamais en clair
    import asyncpg

    from tests.conftest import ADMIN_URL, DB

    url = ADMIN_URL.replace("postgresql+asyncpg://", "postgresql://").rsplit("/", 1)[0]
    conn = await asyncpg.connect(f"{url}/{DB}")
    try:
        stored = await conn.fetchval(
            "SELECT secret_encrypted FROM ai_provider_keys WHERE last4 = 'ABCD' "
            "ORDER BY created_at DESC LIMIT 1"
        )
    finally:
        await conn.close()
    assert stored.startswith("d1:") and ORG_KEY not in stored

    r = await _chat(client, user, system="Réponds en français.", max_tokens=200)
    assert r.status_code == 200
    events = events_of(r.text)
    assert [e for e, _ in events] == ["start", "delta", "delta", "done"]
    assert "".join(d["text"] for e, d in events if e == "delta") == "Bonjour Arnaud"
    done = events[-1][1]
    # 12 jetons en entrée à 4 $/M + 5 en sortie à 20 $/M = 148 micro-dollars
    assert done["cost_usd"] == pytest.approx(0.000148)

    sent = rec.anthropic[0]
    body = json.loads(sent.content)
    auth = sent.headers.get("x-api-key") or sent.headers["authorization"].removeprefix("Bearer ")
    assert auth == ORG_KEY
    assert body["model"] == "claude-opus-5-5" and body["max_tokens"] == 200
    assert body["system"] == "Réponds en français." and body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in sent.headers["anthropic-beta"]

    usage = (await client.get("/api/v1/ai/usage", headers=user["headers"])).json()
    assert usage["calls"] == 1 and usage["spent_usd"] == pytest.approx(0.000148)
    assert usage["by_model"][0]["input_tokens"] == 12
    assert usage["budget_usd"] == 5.0


async def test_openai_stream_and_request_format(client, make_user, fake_providers, monkeypatch):
    rec, _ = fake_providers
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-platform-openai-000000000000")
    user = await make_user()
    r = await _chat(client, user, model="gpt-6.2-astra", system="Sois bref.")
    events = events_of(r.text)
    assert "".join(d["text"] for e, d in events if e == "delta") == "Salut !"
    done = events[-1][1]
    assert done["input_tokens"] == 20 and done["output_tokens"] == 3
    body = json.loads(rec.openai[0].content)
    assert rec.openai[0].url.path == "/v1/chat/completions"
    assert body["stream_options"] == {"include_usage": True}
    assert body["messages"][0] == {"role": "system", "content": "Sois bref."}
    assert rec.openai[0].headers["authorization"] == "Bearer sk-platform-openai-000000000000"


async def test_fallback_to_other_provider_on_outage(client, make_user, fake_providers, monkeypatch):
    rec, responses = fake_providers
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-platform-0000000000000")
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-platform-openai-000000000000")
    monkeypatch.setattr(get_settings(), "mistral_api_key", "")
    responses["anthropic"] = lambda: (503, b'{"type":"error","error":{"type":"overloaded_error"}}')
    user = await make_user()
    r = await _chat(client, user)
    names = [e for e, _ in events_of(r.text)]
    assert names == ["start", "fallback", "start", "delta", "delta", "done"]
    fb = events_of(r.text)[1][1]
    assert fb == {"from": "claude-opus-5-5", "to": "gpt-6.2-astra", "reason": "provider_error"}
    usage = (await client.get("/api/v1/ai/usage", headers=user["headers"])).json()
    assert usage["calls"] == 2 and usage["errors"] == 1


async def test_auth_error_is_not_retried_elsewhere(client, make_user, fake_providers, monkeypatch):
    _, responses = fake_providers
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-platform-0000000000000")
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-platform-openai-000000000000")
    responses["anthropic"] = lambda: (
        401,
        b'{"type":"error","error":{"type":"authentication_error"}}',
    )
    user = await make_user()
    events = events_of((await _chat(client, user)).text)
    assert [e for e, _ in events] == ["start", "error"]
    assert events[1][1]["code"] == "provider_auth"


async def test_budget_blocks_calls(client, make_user, fake_providers, monkeypatch):
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-platform-0000000000000")
    user = await make_user()
    r = await client.patch(
        "/api/v1/ai/settings", json={"monthly_budget_usd": 0}, headers=user["headers"]
    )
    assert r.status_code == 200 and r.json()["monthly_budget_usd"] == 0
    r = await _chat(client, user)
    assert r.status_code == 429 and r.json()["code"] == "ai_budget_exceeded"


async def test_unknown_model_rejected(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-platform-0000000000000")
    user = await make_user()
    r = await _chat(client, user, model="modele-invente")
    assert r.status_code == 422 and r.json()["code"] == "ai_unknown_model"


async def test_member_cannot_manage_keys_or_settings(client, make_user):
    from app.core.security import create_access_token, decode_token

    user = await make_user()
    claims = decode_token(user["access_token"], "access")
    token = create_access_token(
        UUID(claims["sub"]), UUID(claims["org"]), "member", UUID(claims["sid"])
    )
    h = {"Authorization": f"Bearer {token}"}
    assert (
        await client.put("/api/v1/ai/keys/openai", json={"api_key": ORG_KEY}, headers=h)
    ).status_code == 403
    assert (
        await client.patch("/api/v1/ai/settings", json={"monthly_budget_usd": 99}, headers=h)
    ).status_code == 403
    assert (await client.get("/api/v1/ai/usage", headers=h)).status_code == 200


async def test_keys_and_usage_are_isolated_between_orgs(client, make_user, fake_providers):
    alice, bob = await make_user(), await make_user()
    await client.put(
        "/api/v1/ai/keys/anthropic", json={"api_key": ORG_KEY}, headers=alice["headers"]
    )
    await _chat(client, alice)
    assert (await client.get("/api/v1/ai/keys", headers=bob["headers"])).json() == []
    usage = (await client.get("/api/v1/ai/usage", headers=bob["headers"])).json()
    assert usage["calls"] == 0 and usage["spent_usd"] == 0
    r = await client.delete("/api/v1/ai/keys/anthropic", headers=bob["headers"])
    assert r.status_code == 404
