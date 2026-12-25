# Mettre AION en ligne pour le tester (Render, gratuit)

Ce guide crée une version de test d'AION accessible depuis un navigateur ou un téléphone,
avec de vrais agents IA. Il ne demande ni carte bancaire ni terminal : tout se fait dans le
navigateur.

## Ce que ça coûte

- **Render (hébergement)** : 0 €. Offre gratuite, sans carte bancaire.
- **Anthropic (IA)** : payé à l'usage sur ta clé. Une discussion coûte environ 0,001 à 0,01 $.
  Le budget IA d'AION est plafonné à 5 $ par mois, et tu peux fixer une limite chez Anthropic.

## Les limites de l'offre gratuite

- Après 15 minutes sans visite, le service s'endort. La visite suivante le réveille, ce qui
  prend **1 à 3 minutes** : la première page peut charger longtemps. C'est normal.
- La base de données gratuite **expire au bout de 30 jours** : Render prévient par e-mail.
  Il faut alors en recréer une (les comptes et les conversations de test sont perdus), ou
  passer à l'offre payante de la base (environ 6 $ par mois).
- Les e-mails (mot de passe oublié) ne sont pas envoyés : ils apparaissent seulement dans
  les journaux (« Logs ») du service Render.
- Seules les adresses e-mail que tu as invitées peuvent créer un compte.

## Avant de commencer

Les pull requests des agents (#4) et de cette mise en ligne doivent être fusionnées dans
`main`, car Render lit la branche `main` du dépôt.

## Étapes

1. **Crée une clé Anthropic réservée à ce test.** Sur
   [console.anthropic.com](https://console.anthropic.com), ouvre « API Keys », clique sur
   « Create Key » et nomme-la `aion-render`. Copie-la et garde la page ouverte. Dans
   « Limits », vérifie qu'une limite de dépense mensuelle est fixée (par exemple 10 $).
2. **Crée ton compte Render.** Va sur [render.com](https://render.com), clique sur
   « Get Started » et choisis **« GitHub »** pour t'inscrire avec ton compte GitHub.
3. **Autorise Render à lire le dépôt.** Quand GitHub le demande, choisis « Only select
   repositories », sélectionne `elemiah69/AION`, puis « Install ».
4. **Lance la création.** Dans le tableau de bord Render, clique sur **« New + »** puis
   **« Blueprint »**. Choisis le dépôt `AION`, branche `main`. Render lit le fichier
   `render.yaml` et affiche deux éléments : le service `aion` et la base `aion-db`.
5. **Remplis les deux champs demandés :**
   - `AION_ANTHROPIC_API_KEY` : colle la clé créée à l'étape 1 ;
   - `AION_SIGNUP_ALLOWED_EMAILS` : ton adresse e-mail. Pour inviter d'autres personnes,
     sépare les adresses par des virgules.
6. **Valide** avec « Apply » (ou « Deploy Blueprint »). La première construction prend
   environ **10 à 15 minutes**. Le service passe au vert (« Live ») quand c'est prêt.
7. **Ouvre AION.** Clique sur le service `aion` : son adresse est affichée en haut,
   par exemple `https://aion-xxxx.onrender.com`. Ouvre-la, puis « Créer un compte » avec
   l'adresse invitée. Tu peux ouvrir la même adresse sur ton téléphone.

Ne colle jamais ta clé Anthropic dans une discussion, un e-mail ou un fichier du dépôt :
seulement dans le formulaire Render.

## Après

- **Inviter quelqu'un** : service `aion` > « Environment » > modifie
  `AION_SIGNUP_ALLOWED_EMAILS`, puis « Save Changes » (le service redémarre).
- **Connecter Google Agenda et Gmail** : suis [`connecter-google.md`](connecter-google.md).
- **Changer de clé Anthropic** : même endroit, variable `AION_ANTHROPIC_API_KEY`.
- **Mises à jour** : chaque fusion dans `main` redéploie automatiquement le service.
- **Si le service ne démarre pas** : ouvre « Logs » et transmets les lignes qui contiennent
  `ERREUR` (elles ne contiennent aucun secret).

## Fonctionnement technique

- `render.yaml` décrit un service Web (offre gratuite, région Francfort) et une base
  PostgreSQL 16 gratuite.
- L'image `infra/docker/cloud.Dockerfile` contient l'API et le site Web. Le site écoute sur
  le port public et appelle l'API en interne (`127.0.0.1:8000`).
- Au démarrage, `backend/scripts/cloud_start.py` crée le rôle `aion_app` (non propriétaire,
  soumis à la RLS) avec le compte propriétaire fourni par Render, applique les migrations,
  puis lance l'API. Il refuse de démarrer si `aion_app` peut contourner la RLS.
- `AION_JWT_SECRET`, `AION_MASTER_KEY` et `AION_APP_DB_PASSWORD` sont générés par Render.
  **Ne pas les régénérer** : changer `AION_MASTER_KEY` rend illisibles les clés IA
  enregistrées par les organisations.
- Limitation de débit en mémoire (`AION_REDIS_URL=memory://`) : suffisant pour une seule
  instance.
- `AION_SIGNUP_ALLOWED_EMAILS` réserve la création de comptes (inscription et connexion
  Google/Apple) aux adresses listées. Vide, tout le monde peut s'inscrire.
