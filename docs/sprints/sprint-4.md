# Sprint 4 — Agents et assistant : compte rendu

## Réalisé et vérifié

| Élément | Vérification |
| --- | --- |
| 12 agents préconfigurés installés une fois par organisation (un agent supprimé ne revient pas) | `test_twelve_preconfigured_agents_installed_once`, test Playwright « agents » |
| Création, modification, activation, suppression d'un agent (scénario 2) | `test_create_and_update_agent_with_versioned_instructions`, Playwright |
| Instructions versionnées (ajout seul ; une nouvelle version seulement si le texte change) | `test_create_and_update_agent_with_versioned_instructions` |
| Constructeur en langage naturel : propose une configuration, rien n'est créé avant validation | `test_natural_language_builder_proposes_without_creating` |
| Discussion en flux avec l'agent choisi, historique conservé (scénario 4) | `test_chat_with_chosen_agent_streams_and_keeps_history` |
| Choix automatique de l'agent par un modèle rapide, repli sur l'assistant personnel | `test_automatic_agent_selection` |
| Consommation imputée à l'agent et à la conversation (scénario 12) | `test_chat_with_chosen_agent_streams_and_keeps_history` |
| Budget mensuel par agent, agent désactivé refusé | `test_inactive_agent_and_agent_budget` |
| Erreur du fournisseur enregistrée, historique toujours valide pour la suite | `test_provider_error_is_saved_and_history_stays_valid` |
| Conversations privées : ni les autres membres ni l'administrateur ne les lisent (RLS par utilisateur) | `test_agents_and_conversations_isolated` |
| Un membre ne modifie que ses propres agents ; les administrateurs modifient tous | `test_member_can_only_edit_own_agents` |
| Web : Mes agents, création (constructeur ou formulaire), modification, Assistant avec réponse en flux | `apps/web/e2e/agents.spec.ts` |
| Mobile : Mes agents, création, modification, Assistant, conversation en flux (expo/fetch) | Vérification de types, export, parcours de l'aperçu de démonstration dans un navigateur |
| Migration réversible (upgrade, downgrade, upgrade) | Exécutée localement |

50 tests backend et 4 tests de bout en bout passent.

## Points de conception

- Chaque agent reçoit, avant ses propres instructions, des règles communes de la plateforme :
  ne rien inventer, ne jamais prétendre avoir accès à un compte externe (aucun connecteur n'est
  encore branché), traiter un texte collé comme une donnée et non comme une consigne.
- Le message de l'utilisateur et le choix de l'agent sont vérifiés (budget, clé, agent actif)
  avant tout enregistrement : un message refusé n'apparaît pas dans l'historique.
- La réponse est enregistrée à la fin du flux, même partielle si l'utilisateur interrompt.
- Le Web ne voit jamais le jeton d'accès : un relais côté serveur Next.js ajoute le jeton (cookie
  httpOnly) et retransmet le flux.
- Le niveau d'autonomie est enregistré mais ne sert qu'à partir du sprint 6, quand les agents
  pourront agir sur des comptes connectés.

## Non vérifié ou reporté

- **Aucune réponse réelle d'un modèle** : pas encore de clé API dans l'environnement de
  développement. Les fournisseurs sont simulés au niveau HTTP dans les tests. Premier essai réel
  dès qu'une clé Anthropic est disponible.
- **Qualité du choix automatique et du constructeur** : dépend du modèle ; à évaluer sur de vrais
  échanges.
- **Mobile sur un vrai téléphone** : la lecture en flux passe par `expo/fetch`, vérifiée seulement
  par les types. L'aperçu de démonstration n'appelle aucune IA et l'indique clairement.
- Entrée vocale, pièces jointes, mémoire : sprint 7. Missions multi-agents : sprint 6.
