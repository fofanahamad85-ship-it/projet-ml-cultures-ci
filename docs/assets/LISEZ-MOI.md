# Images et logos de l'application

Ce dossier recevra le décor définitif de l'application (logos, images d'en-tête).

Pour les utiliser, il suffit de modifier les variables au début de `docs/css/style.css` :

| Variable | Rôle | Exemple |
|---|---|---|
| `--logo` | logo affiché à gauche du titre | `url("../assets/logo.png")` |
| `--image-entete` | image de fond de l'en-tête | `url("../assets/entete.jpg")` |
| `--couleur-principale` | couleur des boutons, titres et barres | `#2f5d3a` |
| `--couleur-accent` | couleur secondaire | `#c8a046` |

Le logo est masqué tant que `--logo` vaut `none` : pour l'afficher, remplacez aussi `display: none;`
par `display: block;` dans la règle `.logo` de `style.css`.

Conseils : images légères (moins de 200 Ko chacune), car la connexion des utilisateurs peut être lente.
