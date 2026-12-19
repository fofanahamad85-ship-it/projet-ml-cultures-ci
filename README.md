# Modélisation prédictive pour l'agriculture : choix des cultures en fonction des parcelles

Projet de Machine Learning réalisé par **FOFANA Mamadou Junior** et **SERMÉ Issouf**, TS EIT 3,
École Supérieure d'Industrie (ESI), INP-HB, année 2026-2027, sous la direction de **Mme ALLOGBA Stéphanie**.

Ce dépôt accompagne le rapport des étapes 0 et 1. Il contient les données collectées, les programmes
utilisés, les figures et les captures d'écran présentes dans le rapport.

## Le projet en bref

L'objectif est de proposer, pour une parcelle de terre donnée, la culture la plus adaptée à ses
caractéristiques (sol, climat, relief et saison). L'étape 1 a consisté à constituer un jeu de données
réel couvrant toute la Côte d'Ivoire, à le décrire, à le préparer et à sélectionner les variables utiles.

| Élément | Valeur |
|---|---|
| Parcelles | 1 142, sur une grille régulière d'environ 16 km couvrant tout le pays |
| Variables d'entrée | 10 caractéristiques de la parcelle + la saison |
| Cultures étudiées | 20 |
| Jeu de données complet | 2 944 lignes (une ligne par parcelle et par saison) |
| Jeu retenu pour le modèle | 1 812 lignes (grande et petite saison des pluies) |

## Où trouver quoi

| Je veux voir... | J'ouvre... |
|---|---|
| Le jeu de données complet | `1_donnees/finales/jeu_de_donnees_final.xlsx` (feuille « donnees ») |
| La description de chaque variable (unité, type, source) | `1_donnees/finales/jeu_de_donnees_final.xlsx` (feuille « dictionnaire ») |
| Le jeu de données standardisé | `1_donnees/finales/jeu_de_donnees_standardise.xlsx` |
| Le jeu de données retenu pour le modèle | `1_donnees/finales/jeu_de_donnees_modele.xlsx` |
| Les données telles que collectées | `1_donnees/brutes/` |
| Les programmes de collecte | `2_collecte/` |
| Les programmes d'analyse (étape 1.2 à 1.4) | `3_analyses/` |
| Les figures du rapport | `4_figures/` |
| Les captures d'écran du rapport | `5_captures/` |
| Les photos de la visite du laboratoire de pédologie | `6_visite_laboratoire/` |
| Le premier essai de collecte (197 parcelles) | `7_essai_pilote/` |

## Sources des données

| Donnée | Source | Licence |
|---|---|---|
| Sol (pH, azote, phosphore, potassium, carbone organique, texture), couche 0-20 cm | iSDAsoil, iSDA (Innovative Solutions for Decision Agriculture), résolution 30 m | CC BY 4.0 |
| Pluviométrie et température (moyennes sur plusieurs années) | NASA POWER | Données publiques |
| Altitude et pente | Modèle numérique de terrain SRTM 30 m, via OpenTopoData | Données publiques |
| Culture cible | FAO GAEZ v5, indice d'aptitude des cultures (environ 1 km), climat 2001-2020 | CC BY 4.0 |
| Exigences des cultures | FAO ECOCROP | - |
| Contour de la Côte d'Ivoire (carte) | Natural Earth | Domaine public |

Les valeurs de sol d'iSDAsoil sont des valeurs prédites par un modèle et non des mesures de laboratoire.
La rétention en eau a été estimée à partir de la texture et de la matière organique (Saxton et Rawls, 2006).

## Les variables

| Variable | Unité | Rôle |
|---|---|---|
| `ph` | sans unité | entrée |
| `matiere_organique` | % | entrée |
| `azote_N` | g/kg | entrée |
| `phosphore_P` | mg/kg | entrée |
| `potassium_K` | cmol/kg | entrée |
| `retention_eau_CRE` | % | entrée |
| `pluviometrie_annuelle` | mm/an | entrée |
| `altitude` | m | entrée |
| `pente` | % | entrée |
| `temperature_moy` | °C | entrée |
| `saison` | texte | entrée |
| `culture_cible` | texte | sortie (ce que le modèle doit prédire) |
| `id`, `zone`, `lat`, `lon` | - | identification de la parcelle (non utilisées par le modèle) |

## Ordre des programmes

**Collecte (`2_collecte/`)**

1. `decouverte_gaez.py` : liste des cartes FAO GAEZ disponibles et test de lecture
2. `collecte_isda.py` : propriétés du sol des 1 166 points de la grille (compte iSDA nécessaire)
3. `collecte_climat_relief.py` : pluviométrie, température, altitude et pente
4. `collecte_gaez.py` : indices d'aptitude des 20 cultures
5. `assemblage_jeu_final.py` : fusion des sources, conversions d'unités et construction de la culture cible

**Analyses (`3_analyses/`)**

1. `parametres_descriptifs.py` : types, valeurs manquantes, moyenne, écart-type, quartiles, etc.
2. `boites_moustaches.py` : boîtes à moustaches et valeurs hors moustaches (règle IQR)
3. `demonstration_erreurs.py` : détection et correction d'erreurs simulées
4. `standardisation.py` : comparaison normalisation / standardisation et encodage de la saison
5. `ingenierie_caracteristiques.py` : corrélations, causalité, pertinence et sélection des variables
6. `figures_complementaires.py` : boîtes à moustaches individuelles, répartition des cultures, carte

## Relancer les programmes

Python 3.11 ou plus récent. Installation des bibliothèques :

```
pip install -r requirements.txt
```

Les programmes d'analyse se lancent depuis n'importe quel dossier, par exemple :

```
python 3_analyses/parametres_descriptifs.py
```

Les programmes de collecte n'ont pas besoin d'être relancés : leurs résultats sont déjà dans
`1_donnees/brutes/`. Le programme `collecte_isda.py` demande un identifiant iSDA au clavier ;
aucun identifiant n'est enregistré dans ce dépôt.

## Application web

**Adresse** : à venir (GitHub Pages, dossier `docs/` de ce dépôt).

**Lancement en local** (depuis la racine du dépôt) :

```
python -m http.server 8000 --directory docs
```

puis ouvrir http://localhost:8000 (application) et http://localhost:8000/verification.html
(contrôle : les prédictions du JavaScript sont identiques à celles de scikit-learn).

**Fonctionnement** :

1. `9_application/export_modele.py` exporte dans `docs/data/` la forêt aléatoire finale (300 arbres),
   les paramètres de standardisation, le K-means, la grille des 1 142 parcelles et les limites des variables.
2. Le site n'a pas de serveur : tous les calculs se font dans le navigateur, en JavaScript simple.
3. L'agriculteur indique la localisation de sa parcelle (carte, coordonnées ou localité) et/ou ses valeurs
   de sol, de climat et de relief, puis la saison.
4. Chaque valeur est contrôlée (impossible, unité douteuse, hors domaine, rare) ; rien n'est modifié sans son accord.
5. Les valeurs manquantes sont complétées à partir des 10 parcelles d'apprentissage les plus semblables,
   et le modèle fait la moyenne des prédictions des 10 versions.
6. Le résultat donne les 3 cultures les plus adaptées, une fiabilité (élevée, moyenne, faible) et la zone
   agro-écologique (K-means).
7. Les saisies et les retours de récolte peuvent être envoyés de façon anonyme, avec consentement
   (adresse de collecte à configurer dans `docs/js/config.js`).
8. `9_application/apprentissage_continu.py` (lancé à la main ou par `.github/workflows/reentrainement.yml`)
   produit un rapport de dérive et réentraîne le modèle quand au moins 30 retours « bon » sont disponibles.
