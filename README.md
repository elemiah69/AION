# AION

Plateforme SaaS d'assistants IA : chaque utilisateur pilote une équipe d'agents spécialisés,
reliés à ses outils (messagerie, agenda, stockage…), et garde la main sur toute action sensible.

Le dossier de conception (architecture, schéma de base, plan du MVP, coûts) est résumé dans
[`docs/architecture.md`](docs/architecture.md).

## État d'avancement

| Sprint | Contenu | État |
| --- | --- | --- |
| 1. Fondations | Backend FastAPI, PostgreSQL avec RLS, migrations, authentification, MFA, audit, CI | Terminé |
| 2. Interfaces de base | Web, mobile, design system, mot de passe oublié, connexion Google et Apple | Terminé |
| 3. Passerelle IA | Fournisseurs IA côté serveur, quotas, coûts | Terminé |
| 4. Agents et assistant | 12 agents, constructeur, discussion en flux, choix automatique | En cours de revue |
| 5. Connecteurs et Google | OAuth, Google Agenda et Gmail en lecture | À venir |

Ce qui fonctionne et a été testé est listé dans [`docs/sprints/`](docs/sprints/), sprint par sprint.

## Tester en ligne

Une version de test peut être mise en ligne gratuitement sur Render, sans terminal :
voir [`docs/deploiement-test.md`](docs/deploiement-test.md).

## Démarrer en local

Prérequis : Docker, Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 22 et pnpm 10.

```bash
cp .env.example .env                        # puis remplacer chaque valeur
docker compose -f infra/compose.dev.yml up -d
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload        # API sur http://localhost:8000, doc sur /docs
```

Interfaces (dans un autre terminal, à la racine) :

```bash
pnpm install
cp apps/web/.env.example apps/web/.env.local
pnpm --filter @aion/web dev                 # http://localhost:3000
cp apps/mobile/.env.example apps/mobile/.env
pnpm --filter @aion/mobile start            # QR code pour Expo Go
```

Après un changement d'API : `cd backend && uv run python scripts/export_openapi.py
../packages/api-client/openapi.json`, puis `pnpm api:generate`.

## Tests

```bash
cd backend
uv run pytest -q          # nécessite un PostgreSQL local (voir AION_TEST_ADMIN_URL)
uv run ruff check .
cd .. && pnpm -r typecheck
pnpm --filter @aion/web build && pnpm --filter @aion/web test:e2e   # lance l'API sur une base aion_e2e
```

## Structure

```text
backend/        API FastAPI, migrations Alembic, tests
apps/           mobile (Expo) et web (Next.js) ; admin au sprint 8
packages/       client API typé, design tokens, textes (i18n)
infra/          Docker, Compose, rôles PostgreSQL
docs/           architecture, décisions (ADR), comptes rendus de sprint
```

## Règles du dépôt

- `main` est protégée ; tout passe par une pull request avec CI verte.
- Aucune clé réelle dans le dépôt : seulement `.env.example`.
- Une fonctionnalité n'est « terminée » que si elle est implémentée et testée.
