# Sprint 5 — Google Agenda et Gmail en lecture : compte rendu

Mise en service : [`../connecter-google.md`](../connecter-google.md).

## Réalisé et vérifié

| Élément | Vérification |
| --- | --- |
| Connexion Google (OAuth, code + PKCE), autorisations en lecture seule uniquement | `test_connect_read_only_encrypted_then_disconnect` |
| Demande liée à l'utilisateur qui l'a lancée : un tiers ne peut pas rattacher son compte | `test_state_is_bound_to_the_user` |
| Jetons chiffrés par la clé de l'organisation ; déconnexion = effacement et révocation | `test_connect_read_only_encrypted_then_disconnect` |
| Compte privé : ni les autres membres ni l'administrateur n'y ont accès (RLS) | `test_accounts_are_private` |
| Accord partiel (agenda sans e-mails, ou l'inverse), renouvellement, accès retiré | `test_partial_or_no_permission`, `test_token_refresh_and_expiry` |
| Outils des agents : agenda, recherche et lecture d'e-mails ; 6 tours au plus par réponse | `test_agent_*`, `test_tool_*` |
| Mêmes outils au format OpenAI et Mistral | `test_openai_format_tools` |
| Pages Connexions et Agenda, rendez-vous du jour sur l'accueil | `apps/web/e2e/connexions.spec.ts`, parcours complet avec un Google simulé |

## Corrigé au passage

- **Renouvellement de session en ligne** : après 15 minutes, le site renvoyait vers
  `https://0.0.0.0:10000`. Les redirections sont maintenant relatives.
- **Déconnexions intempestives** : plusieurs requêtes simultanées renouvelaient la session avec le
  même jeton, ce que l'API prenait pour un vol. Elles partagent maintenant un seul renouvellement
  (en mémoire : suffisant pour une seule instance du site).
- **Consommation IA** des appels internes (choix de l'agent, constructeur) enregistrée avant la
  réponse, et non peu après.

## Points de conception

- Les outils sont donnés à tous les agents de l'utilisateur, mais n'ouvrent que son propre compte.
- Le contenu lu n'est pas enregistré ; seule la réponse de l'agent l'est. Il est transmis au
  fournisseur d'IA de l'agent, ce que la page Connexions indique.
- E-mails et rendez-vous sont écrits par des tiers : les règles communes demandent de ne pas obéir
  à leur contenu, et aucun outil ne permet d'agir ou d'envoyer des données.
- Les adresses appelées ne sont plus journalisées (elles contiendraient les recherches Gmail).

## Non vérifié

- **Vrai compte Google** : Google est simulé dans les tests, faute d'identifiants.
- **Vrai modèle avec les outils** : Anthropic était inaccessible depuis l'environnement de
  développement (règle réseau). OpenAI et Mistral n'ont jamais été essayés avec une vraie clé.
- Pièces jointes : seuls leurs noms sont lus. Application mobile : la connexion se fait sur le
  site ; les agents consultent ensuite le compte aussi depuis le mobile.
