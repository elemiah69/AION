"""Agents et conversations (scénarios 2 et 4) : agents préconfigurés, création, constructeur en
langage naturel, discussion en flux, choix automatique de l'agent, budgets, isolation.

Les fournisseurs sont simulés au niveau HTTP (voir test_ai_gateway.py)."""

import json
from collections import deque

import asyncpg
import pytest

from app.core.config import get_settings
from tests.test_ai_gateway import anthropic_ok, events_of, fake_providers  # noqa: F401

PLATFORM_KEY = "sk-ant-platform-0000000000000"


@pytest.fixture
def anthropic_platform(monkeypatch, fake_providers):  # noqa: F811
    monkeypatch.setattr(get_settings(), "anthropic_api_key", PLATFORM_KEY)
    monkeypatch.setattr(get_settings(), "openai_api_key", "")
    monkeypatch.setattr(get_settings(), "mistral_api_key", "")
    rec, responses = fake_providers
    queue: deque = deque()

    def next_response():
        return queue.popleft() if queue else (200, anthropic_ok())

    responses["anthropic"] = next_response
    return rec, queue


def _bodies(rec) -> list[dict]:
    return [json.loads(r.content) for r in rec.anthropic]


async def _agents(client, user) -> list[dict]:
    r = await client.get("/api/v1/agents", headers=user["headers"])
    assert r.status_code == 200, r.text
    return r.json()


async def _new_conversation(client, user, **body) -> dict:
    r = await client.post("/api/v1/conversations", json=body, headers=user["headers"])
    assert r.status_code == 201, r.text
    return r.json()


async def _send(client, user, conv_id, content, **body):
    return await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": content, **body},
        headers=user["headers"],
    )


async def test_twelve_preconfigured_agents_installed_once(client, make_user):
    user = await make_user()
    agents = await _agents(client, user)
    assert len(agents) == 12
    names = {a["name"] for a in agents}
    assert {"Assistant personnel", "Agent développeur", "Agent gestionnaire de projets"} <= names
    assert all(a["instructions"] and a["instructions_version"] == 1 for a in agents)
    templates = (await client.get("/api/v1/agents/templates", headers=user["headers"])).json()
    assert len(templates) == 12

    # Un agent supprimé ne revient pas au prochain affichage
    victim = agents[-1]["id"]
    r = await client.delete(f"/api/v1/agents/{victim}", headers=user["headers"])
    assert r.status_code == 204
    assert len(await _agents(client, user)) == 11


async def test_create_and_update_agent_with_versioned_instructions(client, make_user):
    """Scénario 2 : l'utilisateur crée un agent personnalisé."""
    user = await make_user()
    r = await client.post(
        "/api/v1/agents",
        json={
            "name": "Courriels pro",
            "avatar": "📬",
            "domain": "Messagerie",
            "description": "Trie et prépare les réponses aux e-mails.",
            "instructions": "Tu identifies les messages importants.",
            "model_id": "claude-sonnet-5-5",
            "autonomy_level": 2,
            "monthly_budget_usd": 1.5,
        },
        headers=user["headers"],
    )
    assert r.status_code == 201, r.text
    agent = r.json()
    assert agent["instructions_version"] == 1 and agent["monthly_budget_usd"] == 1.5

    r = await client.patch(
        f"/api/v1/agents/{agent['id']}",
        json={"instructions": "Tu prépares aussi un rapport chaque matin.", "is_active": False},
        headers=user["headers"],
    )
    updated = r.json()
    assert updated["instructions_version"] == 2 and updated["is_active"] is False
    history = (
        await client.get(f"/api/v1/agents/{agent['id']}/instructions", headers=user["headers"])
    ).json()
    assert [h["version"] for h in history] == [2, 1]

    # Même texte : pas de nouvelle version ; modèle inconnu refusé
    r = await client.patch(
        f"/api/v1/agents/{agent['id']}",
        json={"instructions": "Tu prépares aussi un rapport chaque matin."},
        headers=user["headers"],
    )
    assert r.json()["instructions_version"] == 2
    r = await client.patch(
        f"/api/v1/agents/{agent['id']}", json={"model_id": "gpt-0"}, headers=user["headers"]
    )
    assert r.status_code == 422 and r.json()["code"] == "ai_unknown_model"

    logs = (await client.get("/api/v1/audit-logs", headers=user["headers"])).json()
    assert {"agent.created", "agent.updated"} <= {log["action"] for log in logs}


async def test_natural_language_builder_proposes_without_creating(
    client, make_user, anthropic_platform
):
    rec, queue = anthropic_platform
    proposal = {
        "name": "Courriels professionnels",
        "avatar": "📬",
        "description": "Repère les e-mails importants et prépare des réponses.",
        "domain": "Messagerie professionnelle",
        "instructions": "Tu identifies les messages importants et prépares des réponses.",
        "autonomy_level": 2,
        "needs_later": ["Lire les e-mails Gmail"],
    }
    text = "Voici la configuration :\n" + json.dumps(proposal, ensure_ascii=False)
    queue.append((200, anthropic_ok(text_parts=(text,))))
    user = await make_user()
    before = len(await _agents(client, user))
    r = await client.post(
        "/api/v1/agents/draft",
        json={
            "description": "Crée-moi un agent spécialisé dans la gestion de mes courriels "
            "professionnels, qui me présente chaque matin un rapport."
        },
        headers=user["headers"],
    )
    assert r.status_code == 200, r.text
    assert r.json() == proposal
    assert len(await _agents(client, user)) == before  # rien n'est créé sans validation
    body = _bodies(rec)[-1]
    assert "<description>" in body["messages"][0]["content"]
    assert "JSON" in body["system"]

    queue.append((200, anthropic_ok(text_parts=("Je ne peux pas.",))))
    r = await client.post(
        "/api/v1/agents/draft", json={"description": "x" * 20}, headers=user["headers"]
    )
    assert r.status_code == 502 and r.json()["code"] == "agent_builder_failed"
    usage = (await client.get("/api/v1/ai/usage", headers=user["headers"])).json()
    assert usage["calls"] == 2  # les appels du constructeur sont comptés


async def test_chat_with_chosen_agent_streams_and_keeps_history(
    client, make_user, anthropic_platform
):
    """Scénario 4 : l'utilisateur dialogue avec son agent."""
    rec, queue = anthropic_platform
    user = await make_user()
    dev = next(a for a in await _agents(client, user) if a["template_code"] == "agent_developpeur")
    conv = await _new_conversation(client, user, agent_id=dev["id"])
    assert conv["agent"]["name"] == "Agent développeur"

    r = await _send(client, user, conv["id"], "Comment inverser une liste en Python ?")
    assert r.status_code == 200, r.text
    events = events_of(r.text)
    assert [e for e, _ in events] == ["agent", "start", "delta", "delta", "done"]
    assert events[0][1]["name"] == "Agent développeur" and events[0][1]["auto"] is False
    first = _bodies(rec)[-1]
    # Règles de la plateforme, puis rôle et instructions de l'agent
    assert first["system"].startswith("Tu es un agent de la plateforme AION")
    assert "Agent développeur" in first["system"] and "aucun compte externe" in first["system"]
    assert first["messages"] == [
        {"role": "user", "content": "Comment inverser une liste en Python ?"}
    ]

    queue.append((200, anthropic_ok(text_parts=("Avec reversed().",))))
    r = await _send(client, user, conv["id"], "Et sans copie ?")
    second = _bodies(rec)[-1]
    assert [m["role"] for m in second["messages"]] == ["user", "assistant", "user"]
    assert second["messages"][1]["content"] == "Bonjour Arnaud"

    detail = (
        await client.get(f"/api/v1/conversations/{conv['id']}", headers=user["headers"])
    ).json()
    assert detail["title"] == "Comment inverser une liste en Python ?"
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["messages"][3]["content"] == "Avec reversed()."
    assert detail["messages"][1]["agent"]["name"] == "Agent développeur"
    assert detail["messages"][1]["cost_usd"] == pytest.approx(0.000148)

    # Consommation imputée à l'agent (scénario 12)
    dev_after = (await client.get(f"/api/v1/agents/{dev['id']}", headers=user["headers"])).json()
    assert dev_after["month_spent_usd"] == pytest.approx(0.000296)
    listed = (await client.get("/api/v1/conversations", headers=user["headers"])).json()
    assert listed[0]["id"] == conv["id"]


async def test_automatic_agent_selection(client, make_user, anthropic_platform):
    rec, queue = anthropic_platform
    user = await make_user()
    agents = await _agents(client, user)
    finance_index = next(i for i, a in enumerate(agents) if a["template_code"] == "agent_financier")
    queue.append((200, anthropic_ok(text_parts=(str(finance_index + 1),))))  # choix de l'agent
    queue.append((200, anthropic_ok(text_parts=("Voici un budget.",))))  # réponse
    conv = await _new_conversation(client, user)
    assert conv["agent"] is None

    r = await _send(client, user, conv["id"], "Aide-moi à faire le budget du mois.")
    events = events_of(r.text)
    assert events[0][0] == "agent"
    assert events[0][1]["name"] == "Agent financier" and events[0][1]["auto"] is True
    route_body, answer_body = _bodies(rec)[-2:]
    assert route_body["model"] == "claude-haiku-5-5" and route_body["max_tokens"] == 10
    assert "<message>" in route_body["messages"][0]["content"]
    assert "Agent financier" in answer_body["system"]

    # Réponse illisible du routeur : repli sur l'assistant personnel
    queue.append((200, anthropic_ok(text_parts=("je ne sais pas",))))
    r = await _send(client, user, conv["id"], "Bonjour")
    assert events_of(r.text)[0][1]["name"] == "Assistant personnel"


async def test_inactive_agent_and_agent_budget(client, make_user, anthropic_platform):
    user = await make_user()
    agent = (await _agents(client, user))[0]
    conv = await _new_conversation(client, user, agent_id=agent["id"])
    await client.patch(
        f"/api/v1/agents/{agent['id']}", json={"is_active": False}, headers=user["headers"]
    )
    r = await _send(client, user, conv["id"], "Bonjour")
    assert r.status_code == 409 and r.json()["code"] == "agent_inactive"

    await client.patch(
        f"/api/v1/agents/{agent['id']}",
        json={"is_active": True, "monthly_budget_usd": 0.0001},
        headers=user["headers"],
    )
    r = await _send(client, user, conv["id"], "Bonjour")
    assert r.status_code == 200
    r = await _send(client, user, conv["id"], "Encore")
    assert r.status_code == 429 and r.json()["code"] == "ai_budget_exceeded"
    # Le message refusé n'est pas enregistré
    detail = (
        await client.get(f"/api/v1/conversations/{conv['id']}", headers=user["headers"])
    ).json()
    assert len(detail["messages"]) == 2


async def test_provider_error_is_saved_and_history_stays_valid(
    client, make_user, anthropic_platform
):
    rec, queue = anthropic_platform
    user = await make_user()
    agent = (await _agents(client, user))[0]
    conv = await _new_conversation(client, user, agent_id=agent["id"])
    queue.append((401, b'{"type":"error","error":{"type":"authentication_error"}}'))
    r = await _send(client, user, conv["id"], "Premier")
    assert [e for e, _ in events_of(r.text)][-1] == "error"
    await _send(client, user, conv["id"], "Second")
    # Les deux messages utilisateur sont fusionnés : les rôles restent alternés
    assert _bodies(rec)[-1]["messages"] == [{"role": "user", "content": "Premier\n\nSecond"}]
    detail = (
        await client.get(f"/api/v1/conversations/{conv['id']}", headers=user["headers"])
    ).json()
    assert [m["status"] for m in detail["messages"]] == ["ok", "error", "ok", "ok"]


async def test_conversation_management(client, make_user):
    user = await make_user()
    conv = await _new_conversation(client, user)
    r = await client.patch(
        f"/api/v1/conversations/{conv['id']}",
        json={"title": "Projet X", "archived": True},
        headers=user["headers"],
    )
    assert r.json()["title"] == "Projet X" and r.json()["archived"] is True
    active = (await client.get("/api/v1/conversations", headers=user["headers"])).json()
    archived = (
        await client.get("/api/v1/conversations?archived=true", headers=user["headers"])
    ).json()
    assert conv["id"] not in {c["id"] for c in active}
    assert conv["id"] in {c["id"] for c in archived}
    r = await client.delete(f"/api/v1/conversations/{conv['id']}", headers=user["headers"])
    assert r.status_code == 204
    r = await client.get(f"/api/v1/conversations/{conv['id']}", headers=user["headers"])
    assert r.status_code == 404


async def test_agents_and_conversations_isolated(client, make_user, anthropic_platform):
    """Scénario 13 : ni les agents ni les conversations d'un autre utilisateur ne sont
    accessibles, par l'API comme directement en base."""
    alice, bob = await make_user("Alice"), await make_user("Bob")
    alice_agent = (await _agents(client, alice))[0]
    conv = await _new_conversation(client, alice, agent_id=alice_agent["id"])
    await _send(client, alice, conv["id"], "Secret d'Alice")

    h = bob["headers"]
    assert (await client.get(f"/api/v1/agents/{alice_agent['id']}", headers=h)).status_code == 404
    assert (await client.get(f"/api/v1/conversations/{conv['id']}", headers=h)).status_code == 404
    r = await _send(client, bob, conv["id"], "Intrusion")
    assert r.status_code == 404
    r = await client.post("/api/v1/conversations", json={"agent_id": alice_agent["id"]}, headers=h)
    assert r.status_code == 404
    assert (await client.get("/api/v1/conversations", headers=h)).json() == []

    me = (await client.get("/api/v1/me", headers=h)).json()
    from tests.test_isolation import _app_dsn

    conn = await asyncpg.connect(_app_dsn())
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('app.current_user', $1, true), "
                "set_config('app.current_org', $2, true)",
                me["id"],
                me["organization"]["id"],
            )
            assert await conn.fetchval("SELECT count(*) FROM messages") == 0
            assert await conn.fetchval("SELECT count(*) FROM conversations") == 0
            assert (
                await conn.fetchval("SELECT count(*) FROM agents WHERE id = $1", alice_agent["id"])
                == 0
            )
    finally:
        await conn.close()


async def test_member_can_only_edit_own_agents(client, make_user):
    """Les agents sont partagés dans l'organisation ; un membre ne modifie que les siens."""
    from uuid import UUID

    from app.core.security import create_access_token, decode_token
    from tests.test_isolation import _app_dsn

    user = await make_user()
    agent = (await _agents(client, user))[0]
    claims = decode_token(user["access_token"], "access")
    member = {
        "Authorization": "Bearer "
        + create_access_token(
            UUID(claims["sub"]), UUID(claims["org"]), "member", UUID(claims["sid"])
        )
    }
    # On rattache l'agent préconfiguré à personne : seul un administrateur peut alors le modifier
    conn = await asyncpg.connect(_app_dsn())
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('app.current_user', $1, true), "
                "set_config('app.current_org', $2, true)",
                claims["sub"],
                claims["org"],
            )
            await conn.execute("UPDATE agents SET owner_id = NULL WHERE id = $1", agent["id"])
    finally:
        await conn.close()
    r = await client.patch(f"/api/v1/agents/{agent['id']}", json={"name": "X"}, headers=member)
    assert r.status_code == 403
    r = await client.delete(f"/api/v1/agents/{agent['id']}", headers=member)
    assert r.status_code == 403
    mine = await client.post(
        "/api/v1/agents", json={"name": "Le mien", "instructions": "Tu aides."}, headers=member
    )
    r = await client.patch(
        f"/api/v1/agents/{mine.json()['id']}", json={"name": "Le mien 2"}, headers=member
    )
    assert r.status_code == 200
    r = await client.patch(
        f"/api/v1/agents/{agent['id']}", json={"name": "X"}, headers=user["headers"]
    )
    assert r.status_code == 200
