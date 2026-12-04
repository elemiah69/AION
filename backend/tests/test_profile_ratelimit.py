"""Profil, préférences et limitation de débit."""

import secrets


async def test_update_profile(client, make_user):
    user = await make_user("Avant")
    r = await client.patch(
        "/api/v1/me",
        headers=user["headers"],
        json={
            "display_name": "Après",
            "timezone": "Africa/Libreville",
            "persona": "dirigeant",
            "preferences": {"theme": "sombre"},
        },
    )
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["display_name"] == "Après"
    assert me["timezone"] == "Africa/Libreville"
    assert me["preferences"] == {"theme": "sombre"}
    assert (await client.get("/api/v1/me", headers=user["headers"])).json()[
        "persona"
    ] == "dirigeant"


async def test_invalid_timezone_rejected(client, make_user):
    user = await make_user()
    r = await client.patch("/api/v1/me", headers=user["headers"], json={"timezone": "Mars/Base"})
    assert r.status_code == 422


async def test_login_is_rate_limited_per_email(client, make_user):
    user = await make_user()
    wrong = secrets.token_urlsafe(12)  # mauvais mot de passe aléatoire
    codes = []
    for _ in range(11):
        r = await client.post(
            "/api/v1/auth/login", json={"email": user["email"], "password": wrong}
        )
        codes.append(r.status_code)
    assert codes[:10] == [401] * 10
    assert codes[10] == 429
