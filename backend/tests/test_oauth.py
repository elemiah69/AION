"""Connexion Google et Apple : vérification des jetons d'identité.

Les clés du fournisseur sont simulées par une paire RSA générée pour le test. Ce test valide
notre vérification (signature, émetteur, audience, expiration, e-mail vérifié), pas l'échange
réel avec Google ou Apple, qui sera testé avec de vrais identifiants.
"""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.modules.auth import oidc

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch):
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(_KEY.public_key(), as_dict=True)
    jwk.update({"kid": "test-kid", "alg": "RS256", "use": "sig"})

    async def _fetch(url: str) -> dict:
        return {"keys": [jwk]}

    monkeypatch.setattr(oidc, "fetch_jwks", _fetch)


def _token(provider="google", key=_KEY, **overrides) -> str:
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com"
        if provider == "google"
        else "https://appleid.apple.com",
        "aud": "aion-test-google-client" if provider == "google" else "app.aion.test",
        "sub": f"{provider}-subject-{now}-{id(overrides)}",
        "email": f"oauth-{now}-{id(overrides)}@example.com",
        "email_verified": True,
        "name": "Personne Test",
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-kid"})


async def _oauth(client, provider, token):
    return await client.post(f"/api/v1/auth/oauth/{provider}", json={"id_token": token})


async def test_google_signup_then_login_same_account(client):
    token = _token(sub="google-fixed-1", email="google1@example.com")
    first = await _oauth(client, "google", token)
    assert first.status_code == 200, first.text
    me1 = (
        await client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {first.json()['access_token']}"}
        )
    ).json()
    assert me1["email"] == "google1@example.com" and me1["display_name"] == "Personne Test"

    second = await _oauth(
        client, "google", _token(sub="google-fixed-1", email="google1@example.com")
    )
    me2 = (
        await client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {second.json()['access_token']}"}
        )
    ).json()
    assert me2["id"] == me1["id"]


async def test_apple_links_existing_verified_email(client, make_user):
    user = await make_user()
    r = await _oauth(client, "apple", _token("apple", email=user["email"]))
    assert r.status_code == 200
    me = (
        await client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}
        )
    ).json()
    assert me["email"] == user["email"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "une-autre-application"},
        {"iss": "https://faux-emetteur.example"},
        {"exp": int(time.time()) - 10},
    ],
)
async def test_invalid_claims_rejected(client, overrides):
    r = await _oauth(client, "google", _token(**overrides))
    assert r.status_code == 401
    assert r.json()["code"] == "oidc_invalid"


async def test_wrong_signature_rejected(client):
    r = await _oauth(client, "google", _token(key=_OTHER_KEY))
    assert r.status_code == 401


async def test_unverified_email_cannot_create_or_link(client, make_user):
    user = await make_user()
    r = await _oauth(client, "google", _token(email=user["email"], email_verified=False))
    assert r.status_code == 401
