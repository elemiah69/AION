# AION

Plateforme SaaS d'assistants IA : chaque utilisateur pilote une équipe d'agents spécialisés,
reliés à ses outils (messagerie, agenda, stockage…), et garde la main sur toute action sensible.

Le dossier de conception (architecture, schéma de base, plan du MVP, coûts) est résumé dans
[`docs/architecture.md`](docs/architecture.md).

## État d'avancement

| Sprint | Contenu | État |
| --- | --- | --- |
| 1. Fondations | Backend FastAPI, PostgreSQL avec RLS, migrations, authentification, MFA, audit, CI | En cours de revue |
| 2. Interfaces de base | Web, mobile, design system, connexion Google et Apple | À venir |

Ce qui fonctionne et a été testé est listé dans [`docs/sprints/sprint-1.md`](docs/sprints/sprint-1.md).

## Démarrer en local

Prérequis : Docker, Python 3.12+ et [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env                        # puis remplacer chaque valeur
docker compose -f infra/compose.dev.yml up -d
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload        # API sur http://localhost:8000, doc sur /docs
```

## Tests

```bash
cd backend
uv run pytest -q          # nécessite un PostgreSQL local (voir AION_TEST_ADMIN_URL)
uv run ruff check .
```

## Structure

```text
backend/        API FastAPI, migrations Alembic, tests
apps/           mobile (Expo), web et admin (Next.js) — sprint 2
packages/       client API, design tokens, i18n — sprint 2
infra/          Docker, Compose, rôles PostgreSQL
docs/           architecture, décisions (ADR), comptes rendus de sprint
```

## Règles du dépôt

- `main` est protégée ; tout passe par une pull request avec CI verte.
- Aucune clé réelle dans le dépôt : seulement `.env.example`.
- Une fonctionnalité n'est « terminée » que si elle est implémentée et testée.
