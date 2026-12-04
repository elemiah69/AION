-- Rôles de base de données AION (exécuté une fois, par un superutilisateur).
-- aion_owner possède les tables et exécute les migrations.
-- aion_app est le rôle de connexion de l'API : il n'est pas propriétaire, donc soumis à la RLS.
-- En production, remplacer les mots de passe par des secrets générés.
CREATE ROLE aion_owner LOGIN PASSWORD 'aion_owner';
CREATE ROLE aion_app LOGIN PASSWORD 'aion_app' NOBYPASSRLS;
CREATE DATABASE aion OWNER aion_owner;
