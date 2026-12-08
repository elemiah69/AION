"""Inscription, connexion, rafraîchissement, déconnexion, MFA (scénario 1 côté API)."""

import secrets

import pyotp


async def test_signup_gives_access_to_profile(client, make_user):
    user = await make_user("Arnaud")
    r = await client.get("/api/v1/me", headers=user["headers"])
    assert r.status_code == 200
    me = r.json()
    assert me["email"] == user["email"]
    assert me["display_name"] == "Arnaud"
    assert me["organization"]["type"] == "personal"
    assert me["organization"]["role"] == "org_admin"
    assert me["mfa_enabled"] is False


async def test_duplicate_email_is_rejected(client, make_user):
    user = await make_user()
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": user["email"].upper(),
            "password": "un-mot-de-passe-solide",
            "display_name": "X",
        },
    )
    assert r.status_code == 409
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_weak_password_is_rejected(client):
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": "court@example.com", "password": "court", "display_name": "X"},
    )
    assert r.status_code == 422


async def test_login_success_and_wrong_password(client, make_user):
    user = await make_user()
    ok = await client.post(
        "/api/v1/auth/login", json={"email": user["email"], "password": "un-mot-de-passe-solide"}
    )
    assert ok.status_code == 200 and "access_token" in ok.json()
    bad = await client.post(
        "/api/v1/auth/login", json={"email": user["email"], "password": "mauvais-mot-de-passe"}
    )
    assert bad.status_code == 401
    unknown = await client.post(
        "/api/v1/auth/login",
        json={"email": "inconnu@example.com", "password": "mauvais-mot-de-passe"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["code"] == bad.json()["code"]  # pas d'énumération des comptes


async def test_protected_route_requires_token(client):
    assert (await client.get("/api/v1/me")).status_code == 401
    r = await client.get("/api/v1/me", headers={"Authorization": "Bearer faux"})
    assert r.status_code == 401


async def test_refresh_rotates_and_detects_reuse(client, make_user):
    user = await make_user()
    first = await client.post("/api/v1/auth/refresh", json={"refresh_token": user["refresh_token"]})
    assert first.status_code == 200
    new = first.json()
    assert new["refresh_token"] != user["refresh_token"]
    # Réutiliser l'ancien jeton révoque toute la session
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": user["refresh_token"]})
    assert reuse.status_code == 401
    after = await client.post("/api/v1/auth/refresh", json={"refresh_token": new["refresh_token"]})
    assert after.status_code == 401
    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {new['access_token']}"})
    assert me.status_code == 401


async def test_logout_revokes_access_immediately(client, make_user):
    user = await make_user()
    assert (await client.post("/api/v1/auth/logout", headers=user["headers"])).status_code == 204
    assert (await client.get("/api/v1/me", headers=user["headers"])).status_code == 401
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": user["refresh_token"]})
    assert r.status_code == 401


async def test_mfa_setup_then_login_requires_code(client, make_user):
    user = await make_user()
    setup = await client.post("/api/v1/auth/mfa/setup", headers=user["headers"])
    assert setup.status_code == 200
    totp = pyotp.TOTP(setup.json()["secret"])
    wrong = await client.post(
        "/api/v1/auth/mfa/confirm",
        headers=user["headers"],
        json={"code": "000000" if totp.now() != "000000" else "111111"},
    )
    assert wrong.status_code == 401
    ok = await client.post(
        "/api/v1/auth/mfa/confirm", headers=user["headers"], json={"code": totp.now()}
    )
    assert ok.status_code == 204

    login = await client.post(
        "/api/v1/auth/login", json={"email": user["email"], "password": "un-mot-de-passe-solide"}
    )
    assert login.status_code == 200
    body = login.json()
    assert body["mfa_required"] is True and "access_token" not in body

    verified = await client.post(
        "/api/v1/auth/mfa/verify", json={"mfa_token": body["mfa_token"], "code": totp.now()}
    )
    assert verified.status_code == 200
    me = await client.get(
        "/api/v1/me", headers={"Authorization": f"Bearer {verified.json()['access_token']}"}
    )
    assert me.json()["mfa_enabled"] is True


async def test_signup_allowlist_blocks_other_addresses(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "signup_allowed_emails", "Invite@Exemple.org, autre@x.io")
    password = secrets.token_urlsafe(16)
    refused = await client.post(
        "/api/v1/auth/signup",
        json={"email": "intrus@exemple.org", "password": password, "display_name": "Intrus"},
    )
    assert refused.status_code == 403, refused.text
    assert refused.json()["code"] == "signup_closed"
    accepted = await client.post(
        "/api/v1/auth/signup",
        json={"email": "invite@exemple.org", "password": password, "display_name": "Invité"},
    )
    assert accepted.status_code == 201, accepted.text
