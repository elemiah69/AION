# ADR 0001 — Choix structurants de la Phase 1

Date : 4 décembre 2026 · Statut : accepté

## Décisions

1. **Monolithe modulaire** plutôt que microservices : plus simple à sécuriser, tester et
   héberger à petit budget ; un module pourra être extrait si la charge le justifie.
2. **Isolation par RLS PostgreSQL** avec un rôle applicatif non propriétaire, plutôt qu'un
   filtrage seulement applicatif : une requête oubliée ne peut pas fuiter de données.
3. **Authentification maison** (Argon2id, JWT court, rafraîchissement rotatif, TOTP) plutôt
   qu'un service payant par utilisateur.
4. **LangGraph sans les modèles LangChain** : l'orchestration utilise LangGraph, mais chaque
   appel de modèle passe par notre passerelle IA (comptage des coûts, plafonds, secours).
5. **Moteur d'automatisation natif** : la licence n8n (Sustainable Use License) n'autorise pas un
   constructeur de workflows offert aux clients sans licence Enterprise. n8n, Make et Zapier
   deviennent des connecteurs reliés par l'utilisateur.

## Conséquences

- Toute nouvelle table métier doit porter `organization_id` et une politique RLS dans sa
  migration ; les tests d'isolation doivent être étendus à chaque nouveau module.
