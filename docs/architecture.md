# Architecture d'AION (résumé)

Référence complète : dossier de conception de la Phase 1 (validé le 4 décembre 2026).

## Principes

- **Monolithe modulaire** : un backend FastAPI découpé en modules (`app/modules/*`), chacun avec
  `router.py` (présentation), `service.py` (métier), `models.py` et `schemas.py`. Deux processus
  en production : l'API et les workers Celery.
- **Un seul backend** pour le Web, Android et iOS. Les fournisseurs IA, les plateformes connectées
  et le paiement ne sont appelés que depuis le serveur.
- **PostgreSQL 16 + pgvector**, Redis, stockage objet S3.

## Isolation multi-tenant

- Chaque utilisateur reçoit une organisation personnelle à l'inscription.
- Chaque transaction fixe `app.current_user` et `app.current_org` (`app/db/session.py`).
- Les politiques RLS filtrent toutes les tables métier sur ces valeurs.
- L'API se connecte avec le rôle `aion_app`, qui n'est pas propriétaire des tables et ne peut donc
  pas contourner la RLS. Les migrations utilisent `aion_owner`.
- Avant connexion, la table `users` est invisible : deux fonctions `SECURITY DEFINER`
  (`auth_find_user`, `auth_find_session`) exposent uniquement les recherches nécessaires.
- `platform_admins` est inaccessible au rôle applicatif ; la console d'administration aura son
  propre rôle base.

## Authentification

- Mots de passe Argon2id, 12 caractères minimum.
- Jeton d'accès JWT de 15 minutes, lié à une session révocable (vérifiée à chaque requête).
- Jeton de rafraîchissement opaque, stocké haché, renouvelé à chaque usage. La réutilisation d'un
  ancien jeton révoque la session (détection de vol).
- MFA TOTP ; le secret est chiffré en AES-256-GCM (`app/core/crypto.py`).

## Journal d'audit

`audit_logs` est en ajout seul : le rôle applicatif n'a que SELECT et INSERT, et un trigger
interdit UPDATE et DELETE à tous, propriétaire compris.

## Décisions

Voir [`adr/`](adr/).
