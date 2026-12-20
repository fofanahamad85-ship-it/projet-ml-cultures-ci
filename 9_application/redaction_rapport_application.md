# Étape 4 (suite) : améliorations de l'application, collecte des données et espace administrateur

## 1. Point de départ

À la fin de l'étape 4, l'application web statique était en place dans le dossier `docs/` et versionnée sur GitHub (commit `9661e86`). Le modèle retenu, une forêt aléatoire de 300 arbres, est exporté en JSON. Il est exécuté entièrement dans le navigateur, en JavaScript, sans serveur. Avant la mise en ligne publique, nous avons testé l'application en local (`python -m http.server 8000 --directory docs`). Ces essais nous ont conduits à quatre séries d'améliorations :

1. le traitement des parcelles situées hors de la Côte d'Ivoire ;
2. une interface plus attractive, illustrée par des pictogrammes et des photos des cultures ;
3. l'activation de la collecte des saisies et des retours de récolte ;
4. un espace administrateur pour suivre l'application et exploiter les retours.

Aucun calcul du modèle n'a été modifié : les scores présentés à l'étape 3 restent valables.

## 2. Parcelles situées hors de la Côte d'Ivoire

**Problème.** La localisation sert à préremplir les valeurs de climat, de relief et de sol à partir de la parcelle connue la plus proche (grille de 1 142 parcelles). Pour un point situé à l'étranger, cette parcelle « la plus proche » peut se trouver à des centaines de kilomètres. Les valeurs préremplies seraient alors fausses, sans que l'utilisateur le sache.

**Solution.**
- Un point situé à plus de 25 km de toute parcelle connue est considéré comme « hors de la zone couverte ». Aucune valeur n'est préremplie, et les valeurs déjà venues d'un autre lieu sont effacées.
- L'utilisateur saisit lui-même ses valeurs : au moins deux parmi la pluviométrie, le pH, la température et l'altitude.
- La recommandation reste possible, accompagnée d'une alerte. Le modèle n'a appris que sur des parcelles ivoiriennes, et sa réponse n'a de sens que si le sol et le climat ressemblent à ceux du pays. Les contrôles « hors du domaine d'apprentissage » indiquent précisément quelles valeurs s'en écartent.

Une personne vivant à l'étranger obtient ainsi une réponse, avec une mise en garde honnête plutôt qu'une fausse précision.

## 3. Une interface plus attractive

- **Slogan et pictogrammes.** La page d'accueil affiche le slogan « Des recommandations pour une bonne récolte », accompagné d'un pictogramme souriant. Chaque champ et chaque onglet a son pictogramme (sol, pluie, relief, saison, localisation…). Les pictogrammes sont dessinés en SVG dans la page : rien n'est téléchargé en plus, ce qui compte pour une connexion lente.
- **Photos des 20 cultures.** Chacune des trois cultures proposées est présentée avec sa photo. Les 20 images ont été recadrées au format 4:3 (800 × 600 pixels) et compressées (43 à 131 Ko chacune), pour un chargement rapide. Avant la publication, il faudra vérifier que nous avons le droit d'utiliser ces photos (licence libre ou photos personnelles).
- **Personnalisation.** Les couleurs sont regroupées dans des variables CSS : le décor peut être changé sans toucher au reste du code.

## 4. Activation de la collecte des données

### 4.1 Choix technique

GitHub Pages n'héberge que des fichiers statiques et ne peut pas enregistrer de données. Nous avons comparé trois solutions : Google Sheets avec Google Apps Script, une base de données en ligne (Supabase), ou de simples fichiers CSV. Nous avons retenu **Google Sheets avec Apps Script** pour quatre raisons :
- la solution est gratuite et ne demande aucun serveur ;
- les données restent dans notre propre Google Drive ;
- elles sont consultables directement dans un tableur ;
- la mise en place est simple.

Un petit programme Apps Script (`9_application/collecte/collecte_apps_script.gs`) est publié comme « application web ». Il reçoit les envois de l'application et les range dans deux feuilles :

| Feuille | Contenu |
|---|---|
| `saisies` | Paramètres saisis pour une recommandation, culture proposée, fiabilité, zone agro-écologique |
| `retours` | Localisation, saison, année, valeurs éventuelles, culture réellement plantée, rendement (bon / moyen / mauvais), statut d'examen, note de l'administrateur |

La procédure complète de déploiement est décrite dans `9_application/collecte/GUIDE_COLLECTE.md`.

### 4.2 Protection des données et sécurité

- **Anonymat.** Aucun nom, téléphone ni adresse électronique n'est demandé. Un envoi n'est possible que si l'utilisateur coche la case de consentement.
- **Pas de secret dans le code public.** Le code administrateur n'est écrit dans aucun fichier du dépôt ni du site. Il est conservé uniquement dans les propriétés privées du script Google, et toutes les vérifications se font côté Google.
- **Protection contre les essais répétés.** Après 10 codes erronés en 15 minutes, l'accès administrateur est bloqué temporairement.
- **Protection du tableur.** Un texte commençant par `=`, `+`, `-` ou `@` est neutralisé, ce qui empêche l'injection de formules dans la feuille. Un verrou évite que deux envois simultanés s'écrasent.
- **Données jamais versionnées.** Les fichiers CSV de données collectées sont exclus de Git par `.gitignore`.

### 4.3 Comportement côté utilisateur

- Le formulaire « Retour de récolte » envoie les informations et affiche « Merci, vos informations ont été envoyées. ».
- Après un envoi réussi, le formulaire est remis à zéro pour permettre une nouvelle saisie. En cas d'échec (connexion coupée), les champs sont conservés pour que l'utilisateur puisse réessayer sans tout ressaisir.
- Dans l'onglet Recommandation, l'utilisateur peut aussi envoyer sa saisie, de façon facultative et anonyme. Ces saisies servent au suivi de la dérive (section 5).
- Si l'adresse de collecte n'est pas configurée, l'application l'indique sans produire d'erreur.

## 5. L'espace administrateur

Une page `admin.html` permet de suivre l'activité de l'application. Elle n'est liée nulle part sur le site : seules les personnes qui connaissent son adresse et le code peuvent y accéder. Elle est aussi exclue des moteurs de recherche (`noindex`). Elle comporte quatre onglets.

1. **Tableau de bord.** On y trouve les principaux chiffres : nombre de saisies et de retours, retours à examiner, bons rendements, nombre de retours prêts pour le réentraînement (objectif : 30). Des graphiques montrent l'activité par semaine, la répartition par zone agro-écologique, les cultures recommandées et les cultures réellement plantées. Une carte situe les parcelles (saisies en bleu ; retours en vert, orange ou rouge selon le rendement).

2. **Examen des retours de récolte.** Chaque retour est affiché sur une fiche qui comprend :
   - la photo de la culture plantée et le rendement obtenu ;
   - les trois cultures que le modèle aurait proposées pour cette parcelle, recalculées dans le navigateur avec la même méthode que l'application ;
   - l'indication de la présence ou non de la culture plantée parmi ces trois propositions.

   L'administrateur peut filtrer les retours par culture, rendement, zone, saison, année, statut et accord avec le modèle. Il classe chaque retour en « à examiner », « valide » ou « douteux », et peut y ajouter une note. Des liens de recherche (Google Scholar, Google) permettent d'approfondir un cas, par exemple une culture qui réussit là où le modèle ne la proposait pas. Une analyse compare enfin le taux de bons rendements selon que la culture plantée figurait ou non parmi les propositions du modèle.

3. **Suivi de la dérive.** Pour chaque variable, l'onglet compare les valeurs saisies par les utilisateurs aux données d'apprentissage : écart des moyennes (en écarts-types) et part de valeurs hors du domaine. Une alerte apparaît au-delà de 20 % de valeurs hors domaine, ou d'un écart de plus de 0,5 écart-type. Un tel écart signale que les parcelles réelles ne ressemblent plus à celles sur lesquelles le modèle a appris.

4. **Modèle et export.** Cet onglet rappelle les scores du modèle actuel sur le jeu de test. Il permet aussi d'exporter en CSV les retours validés, l'ensemble des retours ou les saisies. Les retours marqués « douteux » ne sont jamais exportés. Ces fichiers alimentent le programme `9_application/apprentissage_continu.py`. Lorsqu'au moins 30 bons retours sont disponibles, ce programme réentraîne la forêt. Il vérifie ensuite qu'elle ne fait pas moins bien sur le jeu de test avant de la publier.

Une solution de secours est prévue : sans connexion au service Google, la page admin peut analyser des fichiers CSV déposés depuis l'ordinateur.

## 6. Tests réalisés

| Test | Résultat |
|---|---|
| Service de collecte en ligne (requête simple) | Le service répond correctement |
| Code administrateur erroné | Refusé avec le message « code administrateur incorrect » |
| Envoi d'un retour de récolte depuis le formulaire | Ligne bien ajoutée dans la feuille ; message de remerciement affiché |
| Connexion avec le bon code | Accès accordé ; le retour envoyé apparaît, avec la zone et les 3 cultures recalculées |
| Annotation d'un retour (statut et note) | Enregistrée dans la feuille Google |
| Test complet sur 40 envois fictifs (serveur de test local) | Chiffres du tableau de bord, filtres, analyse d'accord, dérive et export conformes ; aucune erreur JavaScript |
| Champ « Laquelle ? » (culture « Autre ») | N'apparaît que si « Autre » est choisi |
| Affichage sur petit écran | Menu horizontal et fiches empilées |

Chaque échange avec le service Google prend environ 8 à 10 secondes. Pendant ce délai, l'interface affiche un message d'attente.

## 7. Limites et suite du travail

- Les droits d'utilisation des photos des cultures doivent être vérifiés avant la publication.
- La ligne de test créée pendant l'installation doit être supprimée de la feuille Google.
- GitHub Pages doit être activé (Settings, Pages, branche `main`, dossier `/docs`) pour la mise en ligne.
- Le réentraînement automatique (`.github/workflows/reentrainement.yml`) se lance pour l'instant à la main. La planification hebdomadaire sera activée quand assez de retours auront été collectés.
- Les retours de récolte sont déclaratifs : l'examen par l'administrateur (statut « valide » ou « douteux ») est indispensable avant de les utiliser pour l'apprentissage.
