# Sprint 2 — Interfaces de base : compte rendu

## Réalisé et vérifié

| Élément | Vérification |
| --- | --- |
| Mot de passe oublié : lien à usage unique (30 min), toutes les sessions révoquées après changement | `test_reset_flow`, `test_invalid_token_rejected` |
| Même réponse qu'un compte existe ou non (pas d'énumération des adresses) | `test_unknown_email_gets_same_answer_and_no_email` |
| Limitation de débit (IP et adresse e-mail) sur inscription, connexion, MFA, réinitialisation | `test_login_is_rate_limited_per_email` |
| Profil : nom, fuseau horaire (validé), langue | `test_update_profile`, `test_invalid_timezone_rejected` |
| Google et Apple : vérification de signature, émetteur, audience, expiration | `test_invalid_claims_rejected`, `test_wrong_signature_rejected` |
| Google et Apple : création puis reconnexion au même compte, liaison à un compte existant seulement si l'e-mail est vérifié | `test_google_signup_then_login_same_account`, `test_apple_links_existing_verified_email`, `test_unverified_email_cannot_create_or_link` |
| Design tokens partagés Web et mobile (thèmes clair et sombre) | `packages/ui-tokens` |
| Textes français centralisés, messages d'erreur par code d'API | `packages/i18n` |
| Client API typé généré depuis le schéma OpenAPI, contrôlé en CI | job `api-contract` |
| Web : inscription, tableau de bord, profil, déconnexion, reconnexion, erreur de mot de passe | `apps/web/e2e/auth.spec.ts` (Playwright, contre l'API réelle) |
| Web : jetons en cookies httpOnly, illisibles par le JavaScript de la page | même test |
| Web : renouvellement de session automatique à l'expiration du jeton d'accès | `un accès expiré est renouvelé…` |
| Mobile : bundles Android et iOS compilés | `expo export` (job `frontend`) |

30 tests backend et 2 tests de bout en bout passent ; typecheck des 5 paquets TypeScript sans erreur.

## Architecture des interfaces

- **Web (Next.js 16)** : le navigateur ne voit jamais les jetons. Les formulaires appellent des
  actions serveur qui parlent à l'API et posent des cookies httpOnly (`aion_at`, `aion_rt`).
  `src/proxy.ts` redirige vers `/connexion` sans session, ou vers `/session/refresh` si seul le
  cookie de rafraîchissement reste.
- **Mobile (Expo SDK 58, expo-router)** : jetons dans le trousseau du téléphone
  (`expo-secure-store`), renouvelés automatiquement. 5 onglets : Accueil, Assistant, Agents,
  Alertes, Plus.
- Les compteurs de l'accueil valent 0 parce qu'aucun agent n'existe encore ; aucune donnée
  d'exemple n'est affichée. Les espaces non livrés indiquent leur sprint.

## Aperçu navigateur de l'application mobile

`pnpm --filter @aion/mobile export:demo` puis
`python3 apps/mobile/scripts/build-preview.py apps/mobile/dist-demo apps/mobile/preview/index.html`
produit une page autonome (Expo Web) avec `EXPO_PUBLIC_DEMO=1`. Une fausse API en mémoire
(`src/lib/demo.ts`) remplace le serveur ; un bandeau permanent l'indique. Les builds normales
n'utilisent jamais ce mode.

## Non vérifié ou reporté

- **Google et Apple avec de vrais comptes** : non testé. Les tests utilisent des clés simulées.
  Il faut créer les identifiants (console Google Cloud, compte Apple Developer) puis renseigner
  `AION_GOOGLE_CLIENT_IDS`, `AION_APPLE_CLIENT_IDS` et, côté Web,
  `NEXT_PUBLIC_GOOGLE_CLIENT_ID`, `NEXT_PUBLIC_APPLE_SERVICE_ID`. Sans eux, les boutons ne
  s'affichent pas. Les boutons mobiles arriveront avec ces identifiants (ils exigent une build
  de développement, pas Expo Go).
- **Application mobile sur un appareil** : le code compile et se bundle, mais n'a pas été lancé
  sur un téléphone ou un simulateur dans cet environnement. À essayer avec `pnpm --filter
  @aion/mobile start` et Expo Go.
- Envoi réel des e-mails (SMTP) : le code existe, non testé contre un vrai serveur.
- Redis : le limiteur a été testé en mode mémoire ; le mode Redis n'a pas été exécuté ici.
- Docker (`infra/compose.dev.yml`) : toujours pas exécuté (pas de Docker dans l'environnement).
- Icônes des onglets mobiles et application `admin` : sprint 8.
