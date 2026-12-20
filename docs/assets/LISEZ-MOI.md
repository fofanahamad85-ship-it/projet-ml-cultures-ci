# Images et logos de l'application

Ce dossier recevra le décor définitif de l'application (logos, images d'en-tête).

Pour les utiliser, il suffit de modifier les variables au début de `docs/css/style.css` :

| Variable | Rôle | Exemple |
|---|---|---|
| `--logo` | logo affiché à gauche du titre | `url("../assets/logo.png")` |
| `--image-hero` | illustration du bandeau d'accueil (remplace le paysage dessiné) | `url("../assets/hero.png")` |
| `--couleur-principale` | vert des titres, barres et pictogrammes | `#2f7a3e` |
| `--couleur-sombre` | boutons principaux | `#3b2a1a` |
| `--couleur-accent` | jaune des accents | `#f6c453` |

Le logo est masqué tant que `--logo` vaut `none` : pour l'afficher, remplacez aussi `display: none;`
par `display: block;` dans la règle `.logo` de `style.css`.

Conseils : images légères (moins de 200 Ko chacune), car la connexion des utilisateurs peut être lente.

## Photos des cultures

Une photo par culture, dans `docs/assets/cultures/`, au nom exact ci-dessous (format JPG, environ
800 x 600 pixels, moins de 150 Ko). Tant qu'une photo manque, un pictogramme est affiché à sa place.

| Culture | Fichier |
|---|---|
| Anacarde | `cultures/anacarde.jpg` |
| Arachide | `cultures/arachide.jpg` |
| Banane plantain | `cultures/banane_plantain.jpg` |
| Cacao | `cultures/cacao.jpg` |
| Café | `cultures/cafe.jpg` |
| Coton | `cultures/coton.jpg` |
| Gombo | `cultures/gombo.jpg` |
| Hévéa | `cultures/hevea.jpg` |
| Igname | `cultures/igname.jpg` |
| Maïs | `cultures/mais.jpg` |
| Manioc | `cultures/manioc.jpg` |
| Mil | `cultures/mil.jpg` |
| Niébé | `cultures/niebe.jpg` |
| Oignon | `cultures/oignon.jpg` |
| Palmier à huile | `cultures/palmier_huile.jpg` |
| Patate douce | `cultures/patate_douce.jpg` |
| Riz | `cultures/riz.jpg` |
| Soja | `cultures/soja.jpg` |
| Sorgho | `cultures/sorgho.jpg` |
| Tomate | `cultures/tomate.jpg` |

N'utilisez que des images dont vous avez les droits (photos personnelles, licence libre comme
CC BY ou CC0 avec attribution si demandée, ou image achetée). Pas d'image avec filigrane.
