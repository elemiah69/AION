"""Démarrage de l'API chez un hébergeur (instance de test en ligne).

1. Prépare la base : crée le rôle `aion_app` (soumis à la RLS) avec le compte propriétaire
   fourni par l'hébergeur ;
2. applique les migrations avec ce compte propriétaire ;
3. lance l'API en écoute locale (le site Web l'appelle sur 127.0.0.1).

Variables lues :
- AION_DATABASE_ADMIN_URL : connexion du compte propriétaire de la base (postgresql://…)
- AION_APP_DB_PASSWORD : mot de passe du rôle aion_app (généré par l'hébergeur)
- AION_MASTER_KEY : base64 de 32 octets ; l'alphabet standard (+ /) est accepté
- RENDER_EXTERNAL_URL (fournie par Render) : adresse publique, utilisée par défaut pour
  AION_WEB_APP_URL et AION_CORS_ORIGINS
"""

import asyncio
import os
import subprocess
import sys
from urllib.parse import quote, urlsplit, urlunsplit

import asyncpg

APP_ROLE = "aion_app"


def _asyncpg_url(url: str) -> str:
    return "postgresql+asyncpg://" + url.split("://", 1)[1]


def _with_user(url: str, user: str, password: str) -> str:
    parts = urlsplit(url)
    host = parts.netloc.rsplit("@", 1)[-1]
    netloc = f"{quote(user, safe='')}:{quote(password, safe='')}@{host}"
    return urlunsplit(parts._replace(netloc=netloc))


async def prepare_database(admin_url: str, app_password: str) -> None:
    conn = await asyncpg.connect(admin_url)
    try:
        me = await conn.fetchrow(
            "SELECT rolsuper, rolcreaterole FROM pg_roles WHERE rolname = current_user"
        )
        exists = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", APP_ROLE)
        if not exists and not (me["rolsuper"] or me["rolcreaterole"]):
            sys.exit(
                "ERREUR : le compte de la base ne peut pas créer le rôle aion_app "
                "(droit CREATEROLE absent). Utiliser une base PostgreSQL qui l'autorise."
            )
        # Le mot de passe vient de l'hébergeur (base64) : on refuse tout guillemet par prudence
        if "'" in app_password:
            sys.exit("ERREUR : AION_APP_DB_PASSWORD ne doit pas contenir d'apostrophe")
        if exists:
            # Modifier BYPASSRLS exige ce droit : on ne touche qu'au mot de passe, puis on vérifie
            await conn.execute(f"ALTER ROLE {APP_ROLE} LOGIN PASSWORD '{app_password}'")
        else:
            await conn.execute(
                f"CREATE ROLE {APP_ROLE} LOGIN NOBYPASSRLS PASSWORD '{app_password}'"
            )
        unsafe = await conn.fetchval(
            "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = $1", APP_ROLE
        )
        if unsafe:
            sys.exit("ERREUR : le rôle aion_app contourne la RLS ; refus de démarrer")
        db = await conn.fetchval("SELECT current_database()")
        await conn.execute(f'GRANT CONNECT ON DATABASE "{db}" TO {APP_ROLE}')
        await conn.execute("CREATE EXTENSION IF NOT EXISTS citext")
    finally:
        await conn.close()


def main() -> None:
    admin_url = os.environ["AION_DATABASE_ADMIN_URL"].replace("postgres://", "postgresql://", 1)
    app_password = os.environ["AION_APP_DB_PASSWORD"]
    os.environ["AION_MIGRATION_DATABASE_URL"] = _asyncpg_url(admin_url)
    os.environ["AION_DATABASE_URL"] = _asyncpg_url(_with_user(admin_url, APP_ROLE, app_password))
    public_url = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
    if public_url:
        os.environ.setdefault("AION_WEB_APP_URL", public_url)
        os.environ.setdefault("AION_CORS_ORIGINS", public_url)
    key = os.environ.get("AION_MASTER_KEY", "")
    os.environ["AION_MASTER_KEY"] = key.replace("+", "-").replace("/", "_")

    asyncio.run(prepare_database(admin_url, app_password))
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    port = os.environ.get("AION_API_PORT", "8000")
    os.execv(  # noqa: S606 (remplace ce processus par uvicorn, sans shell)
        sys.executable,
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", port],
    )


if __name__ == "__main__":
    main()
