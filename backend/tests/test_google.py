"""Connexion Google : autorisation, chiffrement, lecture de l'agenda et des e-mails, outils des
agents, isolation.

Google est simulé au niveau HTTP : ces tests valident notre code, pas l'accès réel à Google."""

import base64
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import asyncpg
import httpx
import jwt
import pytest

from app.core.config import get_settings
from app.modules.ai import providers
from app.modules.connectors import google
from tests.test_agents import (  # noqa: F401
    _agents,
    _bodies,
    _new_conversation,
    _send,
    anthropic_platform,
)
from tests.test_ai_gateway import _sse, anthropic_ok, events_of, fake_providers  # noqa: F401
from tests.test_isolation import _app_dsn

ALL_SCOPES = " ".join(google.SCOPES)


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


class FakeGoogle:
    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.scope = ALL_SCOPES
        self.token_error: str | None = None
        self.api_status: tuple[int, dict] | None = None
        self.shared_calendar_fails = False
        self.tokens_issued = 0

    def paths(self) -> list[str]:
        return [r.url.path for r in self.requests]

    def form(self, index: int = -1) -> dict:
        posts = [r for r in self.requests if r.method == "POST"]
        return {k: v[0] for k, v in parse_qs(posts[index].content.decode()).items()}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path == "/token":
            if self.token_error:
                return httpx.Response(400, json={"error": self.token_error})
            self.tokens_issued += 1
            body = {
                "access_token": f"ya29.access-{self.tokens_issued}",
                "expires_in": 3599,
                "scope": self.scope,
            }
            if "grant_type=authorization_code" in request.content.decode():
                body["refresh_token"] = "1//refresh-secret"
                body["id_token"] = jwt.encode({"email": "arnaud@example.com"}, "x" * 32)
            return httpx.Response(200, json=body)
        if path == "/revoke":
            return httpx.Response(200, json={})
        assert request.method == "GET"  # lecture seule
        if self.api_status:
            return httpx.Response(self.api_status[0], json=self.api_status[1])
        status, body = self._read(path, request)
        return httpx.Response(status, json=body)

    def _read(self, path: str, request: httpx.Request):
        if path.endswith("/calendarList"):
            items = [
                {"id": "equipe@group.calendar.google.com", "summary": "Équipe", "selected": True},
                {"id": "arnaud@example.com", "summary": "Arnaud", "primary": True},
                {"id": "masque", "summary": "Masqué"},
            ]
            return self._json({"items": items})
        if "/events" in path:
            meeting = {
                "id": "e1",
                "iCalUID": "uid-1",
                "summary": "Point client",
                "start": {"dateTime": "2026-12-28T09:00:00Z"},
                "end": {"dateTime": "2026-12-28T10:00:00Z"},
                "location": "Libreville",
                "attendees": [{"email": "awa@example.com"}, {"email": "moi", "self": True}],
            }
            if "group.calendar" in path:
                if self.shared_calendar_fails:
                    return 404, {"error": {"code": 404}}
                return self._json({"items": [meeting]})  # doublon du même rendez-vous
            holiday = {
                "id": "e2",
                "summary": "Congé",
                "start": {"date": "2026-12-26"},
                "end": {"date": "2026-12-28"},
            }
            return self._json({"items": [meeting, holiday]})
        if path.endswith("/messages"):
            return self._json({"messages": [{"id": "m1"}], "nextPageToken": "suite"})
        headers = [
            {"name": "From", "value": "Awa <awa@example.com>"},
            {"name": "Subject", "value": "Devis"},
        ]
        message = {
            "id": "m1",
            "internalDate": "1798189200000",
            "labelIds": ["INBOX", "UNREAD"],
            "snippet": "Voici l&#39;offre",
            "payload": {"headers": headers},
        }
        if request.url.params.get("format") == "full":
            message["payload"]["parts"] = [
                {
                    "mimeType": "multipart/alternative",
                    "parts": [
                        {
                            "mimeType": "text/html",
                            "body": {"data": _b64("<style>x{}</style><p>Montant&nbsp;: 500 €</p>")},
                        }
                    ],
                },
                {"mimeType": "application/pdf", "filename": "devis.pdf", "body": {}},
            ]
        return self._json(message)

    @staticmethod
    def _json(body: dict):
        return 200, body


@pytest.fixture
def fake_google(monkeypatch):
    fake = FakeGoogle()

    def handler(request: httpx.Request) -> httpx.Response:
        return fake(request)

    monkeypatch.setattr(google, "http_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(get_settings(), "google_oauth_client_id", "client-test")
    monkeypatch.setattr(get_settings(), "google_oauth_client_secret", "code-secret-test")
    monkeypatch.setattr(get_settings(), "web_app_url", "https://aion.test/")
    return fake


async def _start(client, user) -> dict:
    r = await client.post("/api/v1/connections/google/start", headers=user["headers"])
    assert r.status_code == 200, r.text
    query = parse_qs(urlsplit(r.json()["authorization_url"]).query)
    return {k: v[0] for k, v in query.items()}


async def _connect(client, user):
    query = await _start(client, user)
    return await client.post(
        "/api/v1/connections/google/callback",
        json={"state": query["state"], "code": "code-google"},
        headers=user["headers"],
    )


async def _status(client, user) -> dict:
    return (await client.get("/api/v1/connections/google", headers=user["headers"])).json()


async def _sql(user_headers_me: dict, query: str, *args):
    """Requête avec le rôle applicatif, dans le contexte de l'utilisateur donné."""
    conn = await asyncpg.connect(_app_dsn())
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('app.current_user', $1, true), "
                "set_config('app.current_org', $2, true)",
                user_headers_me["id"],
                user_headers_me["organization"]["id"],
            )
            return await conn.fetch(query, *args)
    finally:
        await conn.close()


async def _me(client, user) -> dict:
    return (await client.get("/api/v1/me", headers=user["headers"])).json()


def tool_use(name: str, args: dict, tool_id: str = "toolu_1") -> bytes:
    """Réponse Anthropic : un bloc de réflexion signé, puis un appel d'outil."""
    message = {
        "id": "msg_tool",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 1},
    }
    blocks = [
        (
            {"type": "thinking", "thinking": "", "signature": ""},
            {"type": "signature_delta", "signature": "sig-abc"},
        ),
        (
            {"type": "tool_use", "id": tool_id, "name": name, "input": {}},
            {"type": "input_json_delta", "partial_json": json.dumps(args)},
        ),
    ]
    events: list = [("message_start", {"type": "message_start", "message": message})]
    for i, (block, delta) in enumerate(blocks):
        events += [
            (
                "content_block_start",
                {"type": "content_block_start", "index": i, "content_block": block},
            ),
            ("content_block_delta", {"type": "content_block_delta", "index": i, "delta": delta}),
            ("content_block_stop", {"type": "content_block_stop", "index": i}),
        ]
    events += [
        (
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": "tool_use", "stop_sequence": None},
                "usage": {"output_tokens": 20},
            },
        ),
        ("message_stop", {"type": "message_stop"}),
    ]
    return _sse(events)


# --- Connexion -----------------------------------------------------------------------------


async def test_not_configured(client, make_user):
    user = await make_user()
    assert await _status(client, user) == {
        "configured": False,
        "status": "disconnected",
        "email": None,
        "calendar": False,
        "gmail": False,
        "connected_at": None,
    }
    r = await client.post("/api/v1/connections/google/start", headers=user["headers"])
    assert r.status_code == 409 and r.json()["code"] == "google_not_configured"


async def test_connect_read_only_encrypted_then_disconnect(client, make_user, fake_google):
    user = await make_user()
    query = await _start(client, user)
    assert query["redirect_uri"] == "https://aion.test/connexions/google/retour"
    assert query["access_type"] == "offline" and query["code_challenge_method"] == "S256"
    scopes = set(query["scope"].split()) - {"openid", "email"}
    assert scopes and all(s.endswith(".readonly") for s in scopes)

    r = await _connect(client, user)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "active" and out["email"] == "arnaud@example.com"
    assert out["calendar"] and out["gmail"]
    form = fake_google.form()
    assert form["code"] == "code-google" and len(form["code_verifier"]) >= 43

    me = await _me(client, user)
    row = (await _sql(me, "SELECT * FROM connected_accounts"))[0]
    assert "refresh-secret" not in str(dict(row)) and "ya29" not in str(dict(row))

    # Se reconnecter remplace le compte au lieu d'en créer un second
    assert (await _connect(client, user)).status_code == 200
    assert len(await _sql(me, "SELECT id FROM connected_accounts")) == 1

    r = await client.delete("/api/v1/connections/google", headers=user["headers"])
    assert r.status_code == 204
    assert fake_google.paths()[-1] == "/revoke"
    assert fake_google.form()["token"] == "1//refresh-secret"
    assert (await _status(client, user))["status"] == "disconnected"
    assert await _sql(me, "SELECT id FROM connected_accounts") == []
    logs = (await client.get("/api/v1/audit-logs", headers=user["headers"])).json()
    assert {"connection.google.connected", "connection.google.disconnected"} <= {
        log["action"] for log in logs
    }


async def test_state_is_bound_to_the_user(client, make_user, fake_google):
    alice, bob = await make_user("Alice"), await make_user("Bob")
    state = (await _start(client, alice))["state"]
    for user, value in ((bob, state), (alice, "faux"), (alice, alice["access_token"])):
        r = await client.post(
            "/api/v1/connections/google/callback",
            json={"state": value, "code": "c"},
            headers=user["headers"],
        )
        assert r.status_code == 400 and r.json()["code"] == "oauth_state_invalid"
    assert fake_google.requests == []  # rien n'est envoyé à Google


async def test_partial_or_no_permission(client, make_user, fake_google):
    user = await make_user()
    fake_google.scope = "openid email"
    r = await _connect(client, user)
    assert r.status_code == 422 and r.json()["code"] == "google_no_scope"
    fake_google.scope = f"openid email {google.SCOPE_GMAIL}"
    out = (await _connect(client, user)).json()
    assert out["gmail"] is True and out["calendar"] is False
    r = await client.get("/api/v1/calendar/events", headers=user["headers"])
    assert r.status_code == 409 and r.json()["code"] == "google_reconnect"
    assert (await _status(client, user))["status"] == "active"  # Gmail reste utilisable


async def test_accounts_are_private(client, make_user, fake_google):
    alice, bob = await make_user("Alice"), await make_user("Bob")
    await _connect(client, alice)
    assert (await _status(client, bob))["status"] == "disconnected"
    r = await client.get("/api/v1/calendar/events", headers=bob["headers"])
    assert r.status_code == 409 and r.json()["code"] == "google_not_connected"
    assert await _sql(await _me(client, bob), "SELECT id FROM connected_accounts") == []


# --- Agenda --------------------------------------------------------------------------------


async def test_calendar_events(client, make_user, fake_google):
    user = await make_user()
    await client.patch(
        "/api/v1/me", json={"timezone": "Africa/Libreville"}, headers=user["headers"]
    )
    await _connect(client, user)
    r = await client.get("/api/v1/calendar/events?days=7", headers=user["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["timezone"] == "Africa/Libreville" and body["truncated"] is False
    # Doublon fusionné, agenda masqué ignoré, heure convertie (UTC+1)
    assert [e["title"] for e in body["events"]] == ["Congé", "Point client"]
    assert body["events"][0]["all_day"] is True
    assert body["events"][1]["start"] == "2026-12-28T10:00:00+01:00"
    assert not any("masque" in p for p in fake_google.paths())

    # Un agenda partagé illisible : les autres restent affichés, l'oubli est signalé
    fake_google.shared_calendar_fails = True
    body = (await client.get("/api/v1/calendar/events", headers=user["headers"])).json()
    assert len(body["events"]) == 2 and body["truncated"] is True


async def test_token_refresh_and_expiry(client, make_user, fake_google):
    user = await make_user()
    await _connect(client, user)
    me = await _me(client, user)
    past = datetime.now(UTC) - timedelta(minutes=5)
    expire = "UPDATE connected_accounts SET access_token_expires_at = $1"
    await _sql(me, expire, past)
    url = "/api/v1/calendar/events"
    for _ in range(2):  # renouvelé une fois, puis réutilisé
        assert (await client.get(url, headers=user["headers"])).status_code == 200
    assert fake_google.tokens_issued == 2
    assert fake_google.requests[-1].headers["Authorization"] == "Bearer ya29.access-2"

    await _sql(me, expire, past)
    fake_google.token_error = "invalid_grant"
    r = await client.get(url, headers=user["headers"])
    assert r.status_code == 409 and r.json()["code"] == "google_reconnect"
    assert (await _status(client, user))["status"] == "expired"


async def test_api_errors_are_explained(client, make_user, fake_google):
    user = await make_user()
    await _connect(client, user)
    fake_google.api_status = (
        403,
        {"error": {"code": 403, "errors": [{"reason": "accessNotConfigured"}]}},
    )
    r = await client.get("/api/v1/calendar/events", headers=user["headers"])
    assert r.status_code == 502 and r.json()["code"] == "google_api_disabled"
    fake_google.api_status = (401, {"error": {"code": 401}})
    r = await client.get("/api/v1/calendar/events", headers=user["headers"])
    assert r.status_code == 409
    assert (await _status(client, user))["status"] == "expired"


# --- Agents --------------------------------------------------------------------------------


async def _agent_conversation(client, user) -> str:
    agent = (await _agents(client, user))[0]
    return (await _new_conversation(client, user, agent_id=agent["id"]))["id"]


async def test_agent_reads_calendar(client, make_user, anthropic_platform, fake_google):  # noqa: F811
    rec, queue = anthropic_platform
    user = await make_user()
    await _connect(client, user)
    conv = await _agent_conversation(client, user)
    args = {"date_debut": "2026-12-26", "date_fin": "2026-12-28"}
    queue.append((200, tool_use("consulter_agenda", args)))
    queue.append((200, anthropic_ok(text_parts=("Tu as un point client.",))))
    r = await _send(client, user, conv, "Qu'ai-je de prévu ?")
    events = events_of(r.text)
    assert [e for e, _ in events] == ["agent", "start", "tool", "delta", "done"]
    assert events[2][1] == {"name": "consulter_agenda"}
    done = events[-1][1]
    assert done["input_tokens"] == 112 and done["output_tokens"] == 25  # total des deux appels

    first, second = _bodies(rec)[-2:]
    assert {t["name"] for t in first["tools"]} == {
        "consulter_agenda",
        "chercher_emails",
        "lire_email",
    }
    assert "aucun compte externe" not in first["system"] and "lecture seule" in first["system"]
    # Le tour de l'assistant est renvoyé tel quel, réflexion signée comprise
    question, assistant, results = second["messages"]
    assert [b["type"] for b in assistant["content"]] == ["thinking", "tool_use"]
    assert assistant["content"][0]["signature"] == "sig-abc"
    result = results["content"][0]
    assert result["tool_use_id"] == "toolu_1" and result["is_error"] is False
    data = json.loads(result["content"])
    assert [e["titre"] for e in data["rendez_vous"]] == ["Congé", "Point client"]
    assert data["rendez_vous"][0]["au"] == "2026-12-27"
    assert data["rendez_vous"][1]["participants"] == ["awa@example.com"]

    # Seule la réponse est enregistrée, pas les données lues chez Google
    detail = (await client.get(f"/api/v1/conversations/{conv}", headers=user["headers"])).json()
    assert [m["content"] for m in detail["messages"]] == [
        "Qu'ai-je de prévu ?",
        "Tu as un point client.",
    ]
    assert detail["messages"][1]["cost_usd"] == pytest.approx(done["cost_usd"])


async def test_agent_searches_and_reads_mail(client, make_user, anthropic_platform, fake_google):  # noqa: F811
    rec, queue = anthropic_platform
    user = await make_user()
    await _connect(client, user)
    conv = await _agent_conversation(client, user)
    queue.append((200, tool_use("chercher_emails", {"requete": "is:unread"})))
    queue.append((200, tool_use("lire_email", {"identifiant": "m1"}, "toolu_2")))
    r = await _send(client, user, conv, "Des e-mails importants ?")
    assert [e for e, _ in events_of(r.text)].count("tool") == 2
    messages = _bodies(rec)[-1]["messages"]
    found = json.loads(messages[2]["content"][0]["content"])
    assert found["messages"][0]["extrait"] == "Voici l'offre" and found["autres_resultats"]
    mail = json.loads(messages[4]["content"][0]["content"])
    assert mail["texte"] == "Montant : 500 €" and mail["pieces_jointes"] == ["devis.pdf"]


async def test_tool_errors_reach_the_model(client, make_user, anthropic_platform, fake_google):  # noqa: F811
    rec, queue = anthropic_platform
    user = await make_user()
    await _connect(client, user)
    conv = await _agent_conversation(client, user)
    queue.append((200, tool_use("consulter_agenda", {"date_debut": "demain", "date_fin": "x"})))
    r = await _send(client, user, conv, "Et demain ?")
    assert events_of(r.text)[-1][0] == "done"
    result = _bodies(rec)[-1]["messages"][2]["content"][0]
    assert result["is_error"] is True and "AAAA-MM-JJ" in result["content"]

    # Accès retiré côté Google : l'agent le sait, et le tour suivant n'a plus d'outils
    fake_google.api_status = (401, {"error": {"code": 401}})
    queue.append((200, tool_use("chercher_emails", {"requete": "x"})))
    await _send(client, user, conv, "Mes e-mails ?")
    result = _bodies(rec)[-1]["messages"][-1]["content"][0]
    assert result["is_error"] is True and "reconnecter" in result["content"]
    await _send(client, user, conv, "Encore")
    last = _bodies(rec)[-1]
    assert "tools" not in last and "reconnecter" in last["system"]


async def test_tool_rounds_are_bounded(client, make_user, anthropic_platform, fake_google):  # noqa: F811
    rec, queue = anthropic_platform
    user = await make_user()
    await _connect(client, user)
    conv = await _agent_conversation(client, user)
    before = len(rec.anthropic)
    for _ in range(6):
        queue.append((200, tool_use("chercher_emails", {"requete": "x"})))
    r = await _send(client, user, conv, "Cherche")
    assert events_of(r.text)[-1][0] == "done"
    bodies = _bodies(rec)[before:]
    assert [b["tool_choice"]["type"] for b in bodies] == ["auto"] * 6 + ["none"]


async def test_openai_format_tools(client, make_user, fake_providers, fake_google, monkeypatch):  # noqa: F811
    """Même boucle avec le format Chat Completions (OpenAI, Mistral), appel reçu par morceaux."""
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-openai-test")
    rec, responses = fake_providers

    def chunk(delta: dict, finish: str | None = None) -> str:
        body = {"model": "gpt-6.2-astra", "choices": [{"delta": delta, "finish_reason": finish}]}
        return f"data: {json.dumps(body)}\n\n"

    part = {"index": 0, "id": "call_1", "function": {"name": "chercher_emails", "arguments": ""}}
    stream = (
        chunk({"tool_calls": [part]})
        + chunk({"tool_calls": [{"index": 0, "function": {"arguments": '{"requete": '}}]})
        + chunk({"tool_calls": [{"index": 0, "function": {"arguments": '"devis"}'}}]})
        + chunk({}, "tool_calls")
        + "data: [DONE]\n\n"
    )
    answers = [(200, stream.encode())]
    default = responses["openai"]
    responses["openai"] = lambda: answers.pop(0) if answers else default()
    user = await make_user()
    await _connect(client, user)
    agent = (await _agents(client, user))[0]
    await client.patch(
        f"/api/v1/agents/{agent['id']}",
        json={"model_id": "gpt-6.2-astra"},
        headers=user["headers"],
    )
    conv = (await _new_conversation(client, user, agent_id=agent["id"]))["id"]
    r = await _send(client, user, conv, "Un devis ?")
    assert [e for e, _ in events_of(r.text)] == ["agent", "start", "tool", "delta", "delta", "done"]
    messages = json.loads(rec.openai[-1].content)["messages"]
    assert messages[-2]["tool_calls"][0]["function"]["arguments"] == '{"requete": "devis"}'
    assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"] == "call_1"
    assert "Devis" in messages[-1]["content"]


def test_mid_answer_fallback_drops_declined_blocks():
    """Après un repli en cours de réponse, les blocs internes du premier modèle sont omis."""

    class Block:
        def __init__(self, type_, id_=""):
            self.type, self.id, self.name, self.input = type_, id_, "chercher_emails", {}

    class Message:
        stop_reason = "tool_use"
        content = [
            Block("thinking"),
            Block("text"),
            Block("tool_use", "ancien"),
            Block("fallback"),
            Block("thinking"),
            Block("tool_use", "nouveau"),
        ]

    calls, message = providers._anthropic_tools(Message())
    assert [c.id for c in calls] == ["nouveau"]
    assert [b.type for b in message["content"]] == ["text", "fallback", "thinking", "tool_use"]
