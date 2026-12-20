# Activer la collecte (Google Sheets + Apps Script)

La collecte enregistre, dans une feuille Google Sheets, les saisies envoyées depuis l'onglet
« Recommandation » et les retours de récolte. La page `admin.html` lit ces données avec un code administrateur.

## 1. Créer la feuille et le script (une seule fois)
1. Sur Google Drive (compte du projet), créer une feuille Google Sheets, par exemple « Collecte cultures CI ».
2. Menu **Extensions > Apps Script**. Effacer le contenu de `Code.gs` et y coller tout le fichier
   `9_application/collecte/collecte_apps_script.gs`. Enregistrer.
3. Choisir le code administrateur : **Paramètres du projet** (roue dentée) > **Propriétés du script** >
   **Ajouter une propriété** : nom `CODE_ADMIN`, valeur = un code long (au moins 12 caractères).
   Ne l'écrire nulle part dans le dépôt ni dans le site.

## 2. Déployer
1. **Déployer > Nouveau déploiement**, type **Application Web**.
2. Exécuter en tant que : **Moi**. Qui a accès : **Tout le monde**.
3. Autoriser l'accès demandé par Google (lecture et écriture de la feuille).
4. Copier l'**URL de l'application Web** (elle se termine par `/exec`).

## 3. Brancher le site
Dans `docs/js/config.js`, remplacer `const URL_COLLECTE = "";` par
`const URL_COLLECTE = "https://script.google.com/macros/s/.../exec";` (l'URL copiée).
Cette URL n'est pas un secret : elle permet seulement d'ajouter des lignes ; lire les données exige le code.

Après une modification du script : **Déployer > Gérer les déploiements > Modifier > Nouvelle version**
(l'URL reste la même).

## 4. Utiliser
- Les onglets `saisies` et `retours` sont créés automatiquement au premier envoi.
- Page administrateur : `admin.html` avec le code.
  Tableau de bord, examen et annotation des retours (statut : à examiner / validé / douteux, note),
  dérive des données, export CSV.
- Réentraînement : exporter `retours.csv` (validés) et `saisies.csv` dans `9_application/collecte/`
  (fichiers ignorés par Git), puis `python 9_application/apprentissage_continu.py`.

## Sécurité et vie privée
- Aucun nom ni contact n'est collecté ; les localisations sont arrondies à 0,01° (environ 1 km).
- Le code administrateur est vérifié par Google ; après 10 essais faux, l'accès est bloqué 15 minutes.
- Les textes commençant par `=`, `+`, `-` ou `@` sont neutralisés (pas de formule injectée dans la feuille).
