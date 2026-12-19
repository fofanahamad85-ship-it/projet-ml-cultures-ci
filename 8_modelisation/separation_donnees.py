import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from journal_sortie import Journal
J = Journal(__file__)                                # journal de sortie et option --bloc N
import json

import joblib
import matplotlib
matplotlib.use("Agg")                                # figures enregistrées sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
pd.set_option("display.max_rows", 40)

NUM = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
       "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
ENTREES = NUM + ["saison_petite_pluie"]              # les 11 variables d'entrée du modèle
CIBLE = "culture_cible"
INFOS = ["id", "zone", "lat", "lon", "culture_2", "culture_3"]   # conservées, mais pas des entrées
JEUX = ["entrainement", "validation", "test"]
NOMS_JEUX = {"entrainement": "Entraînement", "validation": "Validation", "test": "Test"}   # noms affichés
PAS_GRILLE = 0.15                                    # écart entre deux points de la grille, en degrés
POINTS_PAR_COTE = 4                                  # une zone géographique = 4 x 4 points (0,6 degré)
os.makedirs("8_modelisation/donnees", exist_ok=True)
os.makedirs("8_modelisation/figures", exist_ok=True)

J.bloc(1)
# ------------------------------------------------------------ BLOC 1 : chargement des données brutes
print("\n1. CHARGEMENT DES DONNÉES BRUTES (NON STANDARDISÉES)")
df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
print("Jeu complet :", df.shape[0], "lignes")
df = df[df["saison"] != "saison_seche"].reset_index(drop=True)      # décision de l'étape 1
df["saison_petite_pluie"] = (df["saison"] == "petite_pluie").astype(int)
print("Après retrait de la saison sèche :", df.shape[0], "lignes,",
      df["id"].nunique(), "parcelles,", df[CIBLE].nunique(), "cultures")
print("Lignes par saison :", df["saison"].value_counts().to_dict())
print("Variables d'entrée (", len(ENTREES), ") :", ", ".join(ENTREES))
print("Cible :", CIBLE)
print(df[INFOS[:4] + ENTREES + [CIBLE]].head(4))

J.bloc(2)
# ------------------------------------------------------------ BLOC 2 : découpage de la carte en zones géographiques
print("\n2. DÉCOUPAGE DE LA CARTE EN ZONES GÉOGRAPHIQUES")
print("Deux parcelles voisines se ressemblent presque totalement : si l'une est en entraînement et sa voisine")
print("en test, le score serait trop optimiste. On sépare donc les données par zones géographiques entières.")
lat_min, lon_min = df["lat"].min(), df["lon"].min()
# Diviser directement par 0,6 donne des erreurs d'arrondi : un point situé pile sur une frontière donne
# 0,9999999 ou 1,0000001 et tombe au hasard d'un côté ou de l'autre. On numérote donc d'abord chaque
# point de la grille (nombre entier exact), puis on regroupe les numéros par paquets de 4.
i = np.round((df["lat"] - lat_min) / PAS_GRILLE).astype(int)     # numéro de ligne de la grille
j = np.round((df["lon"] - lon_min) / PAS_GRILLE).astype(int)     # numéro de colonne de la grille
df["zone_geo"] = "Z" + (i // POINTS_PAR_COTE).map("{:02d}".format) + (j // POINTS_PAR_COTE).map("{:02d}".format)
par_zone = df.drop_duplicates("id").groupby("zone_geo").size()
print("Méthode : chaque point reçoit un numéro de ligne i et de colonne j sur la grille de 0,15 degré,")
print("puis zone_geo = (i // 4, j // 4). Diviser directement par 0,6 donnerait des erreurs d'arrondi")
print("sur les points situés pile sur une frontière.")
print("Taille d'une zone géographique : 4 x 4 points = 0,6 degré (environ 65 km de côté)")
print("Nombre de zones géographiques :", df["zone_geo"].nunique())
print("Parcelles par zone géographique : min", par_zone.min(), "| moyenne", round(par_zone.mean(), 1),
      "| max", par_zone.max(), "(16 = 4 x 4, le maximum possible)")

J.bloc(3)
# ------------------------------------------------------------ BLOC 3 : répartition des zones géographiques entre les jeux
print("\n3. RÉPARTITION DES ZONES GÉOGRAPHIQUES ENTRE LES TROIS JEUX")
sgkf = StratifiedGroupKFold(n_splits=20, shuffle=True, random_state=42)
df["pli"] = -1
for numero, (_, indices) in enumerate(sgkf.split(df[ENTREES], df[CIBLE], groups=df["zone_geo"])):
    df.loc[indices, "pli"] = numero                   # chaque pli contient environ 5 % des lignes
df["jeu"] = np.where(df["pli"] <= 3, "test", np.where(df["pli"] <= 6, "validation", "entrainement"))
resume = pd.DataFrame({
    "lignes": df.groupby("jeu").size(),
    "pourcentage": (100 * df.groupby("jeu").size() / len(df)).round(1),
    "parcelles": df.groupby("jeu")["id"].nunique(),
    "zones_geo": df.groupby("jeu")["zone_geo"].nunique()}).loc[JEUX]
resume.loc["total"] = [len(df), 100.0, df["id"].nunique(), df["zone_geo"].nunique()]
print(resume.astype({"lignes": int, "parcelles": int, "zones_geo": int}))
print("On n'obtient pas exactement 65 / 15 / 20 % car on déplace des zones géographiques entières, de tailles")
print("différentes, et non des lignes une par une.")

J.bloc(4)
# ------------------------------------------------------------ BLOC 4 : vérifications
print("\n4. VÉRIFICATIONS")
zones_partagees = (df.groupby("zone_geo")["jeu"].nunique() > 1).sum()
id_partages = (df.groupby("id")["jeu"].nunique() > 1).sum()
print("Zones géographiques présentes dans plusieurs jeux :", zones_partagees)
print("Parcelles (id) présentes dans plusieurs jeux :", id_partages)
for jeu in JEUX:
    print("Cultures présentes dans le jeu", jeu, ":", df.loc[df["jeu"] == jeu, CIBLE].nunique(), "/ 20")
print("\nEffectifs culture x jeu :")
croise = pd.crosstab(df[CIBLE], df["jeu"], margins=True, margins_name="total")[JEUX + ["total"]]
print(croise)
print("\nEffectifs zone x jeu :")
print(pd.crosstab(df["zone"], df["jeu"], margins=True, margins_name="total")[JEUX + ["total"]]
      .reindex(["nord", "centre", "sud", "total"]))

J.bloc(5)
# ------------------------------------------------------------ BLOC 5 : standardisation sans fuite de données
print("\n5. STANDARDISATION SANS FUITE DE DONNÉES")
jeux = {jeu: df[df["jeu"] == jeu].reset_index(drop=True) for jeu in JEUX}
scaler = StandardScaler()
scaler.fit(jeux["entrainement"][NUM])                # appris UNIQUEMENT sur l'entraînement
parametres = pd.DataFrame({"moyenne": scaler.mean_, "ecart_type": scaler.scale_}, index=NUM)
parametres.index.name = "variable"
print("Paramètres calculés sur le jeu d'entraînement :")
print(parametres.round(4))
brut = {jeu: d.copy() for jeu, d in jeux.items()}    # copie brute, utile pour l'exemple
for jeu in JEUX:
    jeux[jeu][NUM] = scaler.transform(jeux[jeu][NUM])  # mêmes paramètres pour les trois jeux
print("\nMoyenne et écart-type après transformation (saison_petite_pluie reste en 0/1) :")
controle = pd.concat({jeu: pd.DataFrame({"moyenne": jeux[jeu][NUM].mean(),
                                         "ecart_type": jeux[jeu][NUM].std(ddof=0)})
                      for jeu in JEUX}, axis=1)
print(controle.round(3))
print("Validation et test ne sont pas exactement à 0 et 1 : c'est normal, ils ont été transformés avec les")
print("paramètres de l'entraînement, sans jamais être vus. C'est justement la preuve qu'il n'y a pas de fuite.")
print("\nExemple pas à pas : parcelle G0001, pluviométrie annuelle")
ligne_g = df.index[df["id"] == "G0001"][0]
jeu_g = df.loc[ligne_g, "jeu"]
x = df.loc[ligne_g, "pluviometrie_annuelle"]
m, s = parametres.loc["pluviometrie_annuelle", "moyenne"], parametres.loc["pluviometrie_annuelle", "ecart_type"]
print("  Jeu de la parcelle :", jeu_g)
print("  Valeur brute x       =", round(x, 2), "mm/an")
print("  Moyenne (entraîn.)   =", round(m, 2))
print("  Écart-type (entraîn.)=", round(s, 2))
print("  z = (x - moyenne) / écart-type = (", round(x, 2), "-", round(m, 2), ") /", round(s, 2), "=", round((x - m) / s, 4))
z_scaler = jeux[jeu_g].loc[jeux[jeu_g]["id"] == "G0001", "pluviometrie_annuelle"].iloc[0]
print("  Valeur z donnée par le StandardScaler :", round(z_scaler, 4))

J.bloc(6)
# ------------------------------------------------------------ BLOC 6 : enregistrement
print("\n6. ENREGISTREMENT")
colonnes = ["id", "zone", "lat", "lon", "zone_geo"] + ENTREES + [CIBLE, "culture_2", "culture_3"]
fichiers = []
for jeu in JEUX:
    chemin = "8_modelisation/donnees/" + jeu + ".xlsx"
    if J.complet:
        jeux[jeu][colonnes].to_excel(chemin, index=False)
    fichiers.append(chemin)
if J.complet:
    joblib.dump(scaler, "8_modelisation/donnees/scaler.joblib")
if J.complet:
    parametres.to_excel("8_modelisation/donnees/parametres_standardisation.xlsx")
fichiers += ["8_modelisation/donnees/scaler.joblib", "8_modelisation/donnees/parametres_standardisation.xlsx"]

# figure a : carte de la séparation
style = {"entrainement": dict(marker="o", facecolors="white", edgecolors="black", s=14, label="Entraînement"),
         "validation": dict(marker="s", c="0.55", s=14, label="Validation"),
         "test": dict(marker="^", c="black", s=18, label="Test")}
fig, ax = plt.subplots(figsize=(8, 8))
contour = json.load(open("1_donnees/contour_cote_divoire.geojson", encoding="utf-8"))
for f in contour["features"]:
    geo = f["geometry"]
    polygones = [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]
    for poly in polygones:
        xy = np.array(poly[0])
        ax.plot(xy[:, 0], xy[:, 1], color="black", linewidth=1.2)
# frontières des zones géographiques : à mi-chemin entre deux points de la grille
for k in range(i.max() // POINTS_PAR_COTE + 2):
    ax.axhline(lat_min + (k * POINTS_PAR_COTE - 0.5) * PAS_GRILLE, color="0.75", linewidth=0.4, zorder=0)
for k in range(j.max() // POINTS_PAR_COTE + 2):
    ax.axvline(lon_min + (k * POINTS_PAR_COTE - 0.5) * PAS_GRILLE, color="0.75", linewidth=0.4, zorder=0)
parcelles = df.drop_duplicates("id")
for jeu in JEUX:
    p = parcelles[parcelles["jeu"] == jeu]
    ax.scatter(p["lon"], p["lat"], linewidths=0.6, **style[jeu])
ax.set_xlabel("Longitude (°)")
ax.set_ylabel("Latitude (°)")
ax.set_title("Séparation des parcelles par zones géographiques de 0,6°")
ax.set_aspect("equal")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3, frameon=True)   # sous la carte
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/carte_separation_zones.png", dpi=150, facecolor="white")
plt.close(fig)

# figure b : répartition des cultures dans chaque jeu (en pourcentage du jeu)
pct = 100 * pd.crosstab(df[CIBLE], df["jeu"], normalize="columns")[JEUX]
pct = pct.sort_values("entrainement", ascending=False)
fig, ax = plt.subplots(figsize=(13, 5.5))
largeur = 0.27
x_pos = np.arange(len(pct))
for k, (jeu, couleur, hachure) in enumerate(zip(JEUX, ["white", "0.6", "black"], ["", "///", ""])):
    ax.bar(x_pos + (k - 1) * largeur, pct[jeu], largeur, color=couleur, edgecolor="black",
           hatch=hachure, linewidth=0.6, label=NOMS_JEUX[jeu])
ax.set_xticks(x_pos)
ax.set_xticklabels(pct.index, rotation=60, ha="right")
ax.set_ylabel("Part des lignes du jeu (%)")
ax.set_title("Répartition des cultures cibles dans chaque jeu")
ax.legend()
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/repartition_cultures_jeux.png", dpi=150, facecolor="white")
plt.close(fig)
fichiers += ["8_modelisation/figures/carte_separation_zones.png",
             "8_modelisation/figures/repartition_cultures_jeux.png"]

if J.complet:
    print("Fichiers créés :")
    for chemin in fichiers:
        print("  {:<58} {:>8.1f} Ko".format(chemin, os.path.getsize(chemin) / 1024))
else:
    print("Option --bloc : aucun fichier enregistré (seule l'exécution complète enregistre).")
