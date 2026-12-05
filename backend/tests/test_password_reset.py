"""Mot de passe oublié : lien par e-mail, usage unique, sessions coupées."""

import re

from app.core import mailer


def _token_from_outbox() -> str:
    assert mailer.outbox, "aucun e-mail envoyé"
    match = re.search(r"jeton=([\w-]+)", mailer.outbox[-1].body)
    assert match
    return match.group(1)


async def test_reset_flow(client, make_user):
    user = await make_user()
    r = await client.post("/api/v1/auth/password/forgot", json={"email": user["email"]})
    assert r.status_code == 202
    assert mailer.outbox[-1].to == user["email"]
    token = _token_from_outbox()

    r = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": token, "password": "nouveau-mot-de-passe-solide"},
    )
    assert r.status_code == 204

    # L'ancienne session est coupée, l'ancien mot de passe ne marche plus
    assert (await client.get("/api/v1/me", headers=user["headers"])).status_code == 401
    old = await client.post(
        "/api/v1/auth/login", json={"email": user["email"], "password": "un-mot-de-passe-solide"}
    )
    assert old.status_code == 401
    new = await client.post(
        "/api/v1/auth/login",
        json={"email": user["email"], "password": "nouveau-mot-de-passe-solide"},
    )
    assert new.status_code == 200

    # Le lien ne sert qu'une fois
    again = await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "password": "encore-un-autre-mdp"}
    )
    assert again.status_code == 400


async def test_unknown_email_gets_same_answer_and_no_email(client):
    r = await client.post("/api/v1/auth/password/forgot", json={"email": "personne@example.com"})
    assert r.status_code == 202
    assert mailer.outbox == []


async def test_invalid_token_rejected(client):
    r = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": "x" * 40, "password": "nouveau-mot-de-passe-solide"},
    )
    assert r.status_code == 400
