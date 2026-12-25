#!/usr/bin/env bash
# Démarre l'API sur une base `aion_e2e` neuve, avec des secrets générés à la volée.
set -euo pipefail
cd "$(dirname "$0")/../../../backend"
HOST="${AION_E2E_PG_HOST:-localhost:5432}"
export AION_ENV=test
export AION_DATABASE_URL="postgresql+asyncpg://aion_app:aion_app@${HOST}/aion_e2e"
export AION_MIGRATION_DATABASE_URL="postgresql+asyncpg://aion_owner:aion_owner@${HOST}/aion_e2e"
export AION_JWT_SECRET="$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')"
export AION_MASTER_KEY="$(python3 -c 'import base64,secrets;print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())')"
export AION_REDIS_URL=memory://
export AION_MAIL_BACKEND=memory
export AION_GOOGLE_OAUTH_CLIENT_ID=client-e2e
export AION_GOOGLE_OAUTH_CLIENT_SECRET=factice
uv run python scripts/prepare_db.py aion_e2e
uv run python -m alembic upgrade head
exec uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
