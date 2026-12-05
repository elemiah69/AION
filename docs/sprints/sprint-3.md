# Sprint 3 — Passerelle IA : compte rendu

## Réalisé et vérifié

| Élément | Vérification |
| --- | --- |
| Appels aux fournisseurs uniquement côté serveur (Anthropic, OpenAI, Mistral) | Aucune clé dans le Web ni le mobile ; `test_org_key_is_encrypted_and_used` |
| Réponse en flux (Server-Sent Events : `start`, `delta`, `fallback`, `done`, `error`) | `test_org_key_is_encrypted_and_used`, `test_openai_stream_and_request_format` |
| Clé de données par organisation (chiffrement par enveloppe), clés API chiffrées avec | `test_envelope_encryption_roundtrip_and_binding`, contrôle direct en base |
| Clé propre à l'organisation prioritaire sur celle de la plateforme ; seuls les 4 derniers caractères sont renvoyés | `test_org_key_is_encrypted_and_used`, test Playwright « réglages IA » |
| Repli vers un autre fournisseur de même gamme en cas de panne (avant tout texte produit) | `test_fallback_to_other_provider_on_outage` |
| Pas de repli sur une clé refusée (erreur affichée) | `test_auth_error_is_not_retried_elsewhere` |
| Coût calculé par appel (jetons × tarif), consommation du mois par modèle | `test_org_key_is_encrypted_and_used` |
| Budget mensuel par organisation : appels bloqués une fois atteint | `test_budget_blocks_calls` |
| Gestion des clés et du budget réservée aux administrateurs, journalisée | `test_member_cannot_manage_keys_or_settings` |
| Isolation entre organisations (clés, consommation) | `test_keys_and_usage_are_isolated_between_orgs` |
| Web : consommation, budget, modèle par défaut, clés (Paramètres) ; crédits IA sur l'accueil | `apps/web/e2e/auth.spec.ts` |
| Migration réversible (upgrade, downgrade, upgrade) | Exécutée localement |

40 tests backend et 3 tests de bout en bout passent.

## Points de conception

- Anthropic passe par le SDK officiel (`anthropic`). Pour Claude Opus 5.5 et Sonnet 5.5, le
  repli côté serveur d'Anthropic en cas de refus est activé (`fallbacks: "default"`).
- OpenAI et Mistral passent par l'API Chat Completions en HTTP (même format de flux).
- Les montants sont en dollars US, la devise de facturation des fournisseurs.
- La consommation est enregistrée en fin de flux, dans sa propre transaction (ajout seul).
- Le contrôle du budget a lieu avant l'appel : un appel en cours peut dépasser légèrement le
  budget. Une réservation préalable du coût maximal viendra avec la facturation (sprint 8).

## Non vérifié ou reporté

- **Aucun appel réel n'a été fait** : pas de clé API dans l'environnement de développement, et le
  réseau y bloque les fournisseurs. Les fournisseurs sont simulés au niveau HTTP. Premier essai
  réel dès qu'une clé est enregistrée (Paramètres > Intelligence artificielle).
- **Tarifs OpenAI et Mistral** : relevés sur des sources tierces (décembre 2026), marqués
  `price_verified: false` et « tarif indicatif ». À confirmer sur les pages officielles avant
  toute facturation. Les tarifs Anthropic viennent de la documentation officielle.
- Identifiants Mistral : alias `*-latest` ; le modèle exact derrière l'alias peut changer.
- Interface de discussion (assistant) : sprint 4, sur cette passerelle.
