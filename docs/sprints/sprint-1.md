# Sprint 1 — Fondations : compte rendu

## Réalisé et vérifié

| Élément | Vérification |
| --- | --- |
| Inscription avec organisation personnelle et rôle administrateur | `test_signup_gives_access_to_profile` |
| Refus des doublons d'e-mail (insensible à la casse) et des mots de passe faibles | `test_duplicate_email_is_rejected`, `test_weak_password_is_rejected` |
| Connexion, même erreur pour un compte inconnu et un mauvais mot de passe | `test_login_success_and_wrong_password` |
| Routes protégées par jeton | `test_protected_route_requires_token` |
| Rafraîchissement rotatif et révocation en cas de réutilisation | `test_refresh_rotates_and_detects_reuse` |
| Déconnexion effective immédiatement | `test_logout_revokes_access_immediately` |
| MFA TOTP : activation, connexion en deux étapes | `test_mfa_setup_then_login_requires_code` |
| Isolation entre organisations au niveau de la base (scénario 13, première version) | `test_rls_hides_other_tenant_rows_at_database_level`, `test_cannot_write_into_another_tenant` |
| Journal d'audit isolé et en ajout seul | `test_audit_logs_api_only_returns_own_organization`, `test_audit_logs_are_append_only` |
| Rôles : un membre simple ne lit pas le journal d'audit | `test_member_cannot_read_audit_logs` |
| Chiffrement AES-256-GCM des secrets | `test_crypto.py` |
| Migration réversible (upgrade, downgrade, upgrade) | Exécutée localement |

17 tests passent sur PostgreSQL 16, et `ruff` ne signale rien.

## Non vérifié ou reporté

- `infra/compose.dev.yml` et le Dockerfile de l'API n'ont pas été exécutés (pas de Docker dans
  l'environnement de développement actuel) : ils seront validés par la CI et au sprint 2.
- Limitation de débit (Redis), mot de passe oublié (envoi d'e-mail), connexion Google et Apple :
  sprint 2.
- Extension pgvector : nécessaire au sprint 7 (mémoire), déjà présente dans l'image Docker.
- Clé de données par organisation (chiffrement par enveloppe) : sprint 3, avec les clés IA.
