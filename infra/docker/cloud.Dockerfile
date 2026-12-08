# Image unique pour une instance de test en ligne (Render, etc.) : API FastAPI + site Next.js.
# Le site écoute sur $PORT et appelle l'API en interne (127.0.0.1:8000).

FROM node:22-slim AS web
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_OUTPUT=standalone
RUN corepack enable
WORKDIR /repo
COPY . .
RUN pnpm install --frozen-lockfile --filter "@aion/web..." \
 && pnpm --filter @aion/web build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 \
    NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 \
    AION_API_URL=http://127.0.0.1:8000 PORT=10000
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node
RUN pip install --no-cache-dir uv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY --from=web /repo/apps/web/.next/standalone /app/web
COPY --from=web /repo/apps/web/.next/static /app/web/apps/web/.next/static
COPY infra/cloud/start.sh /app/start.sh
RUN useradd --create-home --uid 10001 aion
USER aion
EXPOSE 10000
CMD ["/app/start.sh"]
