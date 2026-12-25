# Connecter Google Agenda et Gmail à AION

Ce guide permet à tes agents de **lire** ton agenda et tes e-mails. Ils ne peuvent rien envoyer,
modifier ni supprimer. Compte environ 15 minutes, une seule fois, sans carte bancaire.

Avant de commencer, la mise à jour « Sprint 5 » doit être fusionnée dans `main` et Render doit
afficher « Live ».

Les noms des boutons peuvent varier un peu : Google modifie régulièrement ces pages.

## 1. Créer le projet Google

1. Ouvre <https://console.cloud.google.com/projectcreate> avec ton compte Google.
2. Nom du projet : `AION`. Clique sur **Créer**.
3. En haut de la page, vérifie que le projet **AION** est bien sélectionné. Garde-le sélectionné
   pour toute la suite.

## 2. Activer les deux services

1. Ouvre <https://console.cloud.google.com/apis/library/calendar-json.googleapis.com> et clique
   sur **Activer**.
2. Ouvre <https://console.cloud.google.com/apis/library/gmail.googleapis.com> et clique sur
   **Activer**.

## 3. Préparer l'écran d'autorisation

1. Ouvre <https://console.cloud.google.com/auth/overview> et clique sur **Commencer**.
2. Nom de l'application : `AION`. Adresse d'assistance : la tienne.
3. Audience : choisis **Externe**.
4. Coordonnées : ton adresse e-mail. Accepte les conditions, puis **Créer**.
5. Ouvre <https://console.cloud.google.com/auth/audience>. Dans **Utilisateurs de test**, clique
   sur **Ajouter des utilisateurs** et ajoute l'adresse Gmail que tu veux connecter.

## 4. Créer l'identifiant

1. Ouvre <https://console.cloud.google.com/auth/clients> et clique sur **Créer un client**.
2. Type d'application : **Application Web**. Nom : `AION Render`.
3. Dans **URI de redirection autorisés**, clique sur **Ajouter un URI** et colle exactement :

   ```
   https://aion-uzpn.onrender.com/connexions/google/retour
   ```

4. Clique sur **Créer**. Google affiche un **ID client** et un **code secret**. Garde cette
   fenêtre ouverte : le code secret peut ne plus être affiché ensuite.

## 5. Coller les deux valeurs dans Render

1. Ouvre <https://dashboard.render.com>, puis le service `aion`, puis **Environment**.
2. Ajoute deux variables (Render ne les demande pas tout seul) :
   - `AION_GOOGLE_OAUTH_CLIENT_ID` : l'ID client, qui finit par `.apps.googleusercontent.com` ;
   - `AION_GOOGLE_OAUTH_CLIENT_SECRET` : le code secret.
3. Clique sur **Save Changes** et attends que le service repasse à « Live ».

Ne colle jamais le code secret dans une discussion, un e-mail ou un fichier.

## 6. Connecter ton compte

1. Dans AION, ouvre **Paramètres** et vérifie ton fuseau horaire (`Africa/Libreville`).
2. Ouvre **Connexions** et clique sur **Connecter Google**.
3. Google affiche « Google n'a pas validé cette application ». C'est normal : c'est ta propre
   application. Clique sur **Continuer** (ou « Paramètres avancés », puis « Accéder à AION »).
4. **Coche les deux cases**, agenda et e-mails, puis **Continuer**.
5. AION affiche « Connecté ». Demande à ton assistant : « Quels sont mes rendez-vous cette
   semaine, et ai-je des e-mails non lus importants ? »

## Bon à savoir

- **Reconnexion tous les 7 jours.** Tant que l'application est en mode « Test », Google coupe
  l'accès au bout de 7 jours : il suffit de cliquer sur **Reconnecter Google**. Pour l'éviter,
  ouvre <https://console.cloud.google.com/auth/audience> et clique sur **Publier l'application**,
  puis reconnecte ton compte. L'avertissement de Google reste affiché, et l'application est
  limitée à 100 utilisateurs.
- **Ouvrir AION à des clients** demandera une validation par Google, avec un audit de sécurité
  annuel à cause de Gmail.
- **Coût.** Lire des e-mails consomme plus d'IA qu'une simple question. Le budget mensuel d'AION
  s'applique toujours.
- **Retirer l'accès.** Dans AION, **Connexions** > **Déconnecter**.

## En cas de problème

| Message | Que faire |
| --- | --- |
| `redirect_uri_mismatch` (page Google) | L'adresse de l'étape 4.3 n'est pas exactement la bonne. |
| `access_denied` ou « accès bloqué » (page Google) | Ajoute ton adresse aux utilisateurs de test (étape 3.5). |
| « Une API Google n'est pas activée » | Refais l'étape 2, puis attends quelques minutes. |
| « Google n'est pas encore configuré » | Les deux variables de l'étape 5 manquent ou sont mal nommées. |
| « Pas configurée correctement » | L'ID client ou le code secret est mal copié dans Render. |
