import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from journal_sortie import Journal
J = Journal(__file__)                                # journal de sortie et option --bloc N
import json
import warnings
warnings.filterwarnings("ignore")                    # avertissements non bloquants masqués pour une sortie lisible

import joblib
import matplotlib
matplotlib.use("Agg")                                # figures enregistrées sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 25)
pd.set_option("display.max_rows", 40)

VARIABLES = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
             "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
K_CHOISI = 4
os.makedirs("8_modelisation/modeles", exist_ok=True)
os.makedirs("8_modelisation/resultats", exist_ok=True)
os.makedirs("8_modelisation/figures", exist_ok=True)

J.bloc(1)
# ------------------------------------------------------------ BLOC 1 : données
print("\n1. DONNÉES (UNE LIGNE PAR PARCELLE, SANS ÉTIQUETTE)")
df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
parc = df[df["saison"] == "grande_pluie"].reset_index(drop=True)   # une ligne par parcelle
print("Parcelles :", len(parc), "| variables :", len(VARIABLES))
print("Variables utilisées :", ", ".join(VARIABLES))
print("Ni la saison ni la culture ne sont utilisées : c'est du non supervisé, le modèle ne voit aucune étiquette.")
scaler = StandardScaler()
X = scaler.fit_transform(parc[VARIABLES])            # ajusté sur les 1 142 parcelles
print("Standardisation sur les", len(parc), "parcelles : c'est permis ici, car le regroupement n'est pas évalué")
print("sur un jeu de test ; il sert à décrire le territoire.")

J.bloc(2)
# ------------------------------------------------------------ BLOC 2 : choix du nombre de groupes K
print("\n2. CHOIX DU NOMBRE DE GROUPES K (KMEANS, K DE 2 À 10)")
lignes = []
for k in range(2, 11):
    km_k = KMeans(n_clusters=k, n_init=20, random_state=42).fit(X)
    lignes.append({"K": k, "inertie": km_k.inertia_, "silhouette": silhouette_score(X, km_k.labels_),
                   "davies_bouldin": davies_bouldin_score(X, km_k.labels_)})
choix_k = pd.DataFrame(lignes).set_index("K")
print("Inertie : plus bas = groupes plus serrés | silhouette : plus haut = mieux | Davies-Bouldin : plus bas = mieux")
print(choix_k.round(3))
print("\nChoix : K =", K_CHOISI)
print("  - K=2 a la meilleure silhouette, mais ne sépare que le nord du sud : trop grossier pour conseiller des cultures.")
print("  - K=4 est un pic local de la silhouette ({:.3f}), avec un Davies-Bouldin bas ({:.3f}),".format(
    choix_k.loc[K_CHOISI, "silhouette"], choix_k.loc[K_CHOISI, "davies_bouldin"]))
print("    et correspond à un coude de la courbe d'inertie.")

fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
for ax, (col, titre) in zip(axes, [("inertie", "Inertie (méthode du coude)"),
                                   ("silhouette", "Score de silhouette (plus haut = mieux)"),
                                   ("davies_bouldin", "Indice de Davies-Bouldin (plus bas = mieux)")]):
    ax.plot(choix_k.index, choix_k[col], marker="o", color="black")
    ax.axvline(K_CHOISI, color="black", linestyle="--", linewidth=1)
    ax.set_xticks(choix_k.index)
    ax.set_xlabel("Nombre de groupes K")
    ax.set_title(titre, fontsize=10)
fig.suptitle("Choix du nombre de groupes (K = " + str(K_CHOISI) + " en pointillés)")
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/choix_k.png", dpi=150, facecolor="white")
plt.close(fig)

J.bloc(3)
# ------------------------------------------------------------ BLOC 3 : profil des groupes
print("\n3. PROFIL DES GROUPES (K = " + str(K_CHOISI) + ")")
km = KMeans(n_clusters=K_CHOISI, n_init=20, random_state=42).fit(X)
parc["groupe"] = km.labels_
profils = parc.groupby("groupe")[VARIABLES + ["lat", "lon"]].mean()
profils.insert(0, "effectif", parc.groupby("groupe").size())
# noms donnés automatiquement d'après le profil moyen de chaque groupe
noms = {}
nord = profils["lat"].idxmax()
noms[nord] = "Nord - savane"
ouest = profils.drop(index=nord)["altitude"].idxmax()
noms[ouest] = "Ouest - montagnes"
restants = profils.drop(index=[nord, ouest])
sud = restants["pluviometrie_annuelle"].idxmax()     # le plus pluvieux des groupes de basse altitude
noms[sud] = "Sud - forêt"
noms[restants.drop(index=sud).index[0]] = "Centre-est - transition"
profils.insert(0, "nom", profils.index.map(noms))
print(profils.round(2).T)

symboles = ["o", "s", "^", "D"]
gris = ["white", "0.75", "0.4", "black"]
fig, ax = plt.subplots(figsize=(8, 8.5))
contour = json.load(open("1_donnees/contour_cote_divoire.geojson", encoding="utf-8"))
for f in contour["features"]:
    geo = f["geometry"]
    for poly in ([geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]):
        xy = np.array(poly[0])
        ax.plot(xy[:, 0], xy[:, 1], color="black", linewidth=1.2)
for k, g in enumerate(profils.sort_values("lat", ascending=False).index):
    p = parc[parc["groupe"] == g]
    ax.scatter(p["lon"], p["lat"], marker=symboles[k], facecolors=gris[k], edgecolors="black", s=16,
               linewidths=0.5, label="{} ({} parcelles)".format(noms[g], len(p)))
ax.set_xlabel("Longitude (°)")
ax.set_ylabel("Latitude (°)")
ax.set_title("Groupes de parcelles trouvés par le K-means (K = " + str(K_CHOISI) + ")")
ax.set_aspect("equal")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, frameon=True)
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/carte_groupes.png", dpi=150, facecolor="white", bbox_inches="tight")
plt.close(fig)

J.bloc(4)
# ------------------------------------------------------------ BLOC 4 : groupes et cultures
print("\n4. GROUPES ET CULTURES (GRANDE SAISON DES PLUIES)")
parc["nom_groupe"] = parc["groupe"].map(noms)
croise = pd.crosstab(parc["culture_cible"], parc["nom_groupe"])
print(croise)
print("\nLes 5 cultures les plus fréquentes de chaque groupe :")
for nom in croise.columns:
    top = croise[nom].sort_values(ascending=False, kind="stable").head(5)
    print("  {:<25} {}".format(nom, ", ".join("{} {}".format(c, n) for c, n in top.items())))
print("Sans jamais voir les cultures, le K-means retrouve des zones où dominent des cultures différentes.")

J.bloc(5)
# ------------------------------------------------------------ BLOC 5 : extension à l'ananas
print("\n5. EXTENSION À UNE 21E CULTURE : L'ANANAS")
print("Exigences de l'ananas :")
print("  - pluviométrie annuelle de 800 à 2 500 mm  (FAO ECOCROP, optimum)")
print("  - pH de 4,5 à 8                           (FAO ECOCROP, optimum)")
print("  - température moyenne de 22 à 26 °C       (FAO, fiche ananas)")
parc["convient_ananas"] = (parc["pluviometrie_annuelle"].between(800, 2500) & parc["ph"].between(4.5, 8)
                           & parc["temperature_moy"].between(22, 26))
ananas = pd.DataFrame({"parcelles": parc.groupby("nom_groupe").size(),
                       "conviennent": parc.groupby("nom_groupe")["convient_ananas"].sum(),
                       "part_pct": 100 * parc.groupby("nom_groupe")["convient_ananas"].mean()})
ananas["ananas_associe"] = np.where(ananas["part_pct"] > 50, "oui", "non")
ananas = ananas.sort_values("part_pct")
print(ananas.round(1))
print("Conclusion : l'ananas est associé aux groupes dont la part dépasse 50 % :",
      ", ".join(ananas.index[ananas["ananas_associe"] == "oui"]) + ".")
print("C'est une indication à confirmer sur le terrain, pas une prédiction du modèle supervisé.")

J.bloc(6)
# ------------------------------------------------------------ BLOC 6 : parcelles atypiques
print("\n6. PARCELLES ATYPIQUES")
parc["distance_centre"] = km.transform(X).min(axis=1)   # distance au centre de son propre groupe
seuil = np.percentile(parc["distance_centre"], 99)
atypiques = parc[parc["distance_centre"] > seuil].sort_values("distance_centre", ascending=False)
print("Seuil (99e percentile des distances au centre) : {:.2f}".format(seuil))
print("Parcelles atypiques (au-delà du seuil) :", len(atypiques))
print(atypiques[["id", "lat", "lon", "altitude", "pente", "pluviometrie_annuelle", "nom_groupe",
                 "distance_centre"]].round(2).to_string(index=False))
print("Pour une nouvelle parcelle aussi éloignée de tous les groupes, le système devra prévenir que sa")
print("proposition est moins sûre.")

J.bloc(7)
# ------------------------------------------------------------ BLOC 7 : enregistrement
print("\n7. ENREGISTREMENT")
if J.complet:
    joblib.dump(km, "8_modelisation/modeles/kmeans.joblib")
if J.complet:
    joblib.dump(scaler, "8_modelisation/modeles/scaler_kmeans.joblib")
if J.complet:                                        # enregistré seulement en exécution complète
    with pd.ExcelWriter("8_modelisation/resultats/regroupement.xlsx") as w:
        choix_k.to_excel(w, sheet_name="choix_k")
        profils.to_excel(w, sheet_name="profils")
        croise.to_excel(w, sheet_name="groupes_cultures")
        ananas.to_excel(w, sheet_name="ananas")
        atypiques[["id", "lat", "lon"] + VARIABLES + ["nom_groupe", "distance_centre"]].to_excel(
            w, sheet_name="atypiques", index=False)
        pd.DataFrame({"seuil_atypique": [seuil]}).to_excel(w, sheet_name="atypiques", index=False,
                                                           startcol=len(VARIABLES) + 7)
if J.complet:                                        # enregistré seulement en exécution complète
    with open("8_modelisation/resultats/groupes.json", "w", encoding="utf-8") as f:
        json.dump({"groupes": {str(int(g)): n for g, n in sorted(noms.items())}, "seuil_atypique": float(seuil)},
                  f, ensure_ascii=False, indent=2)
fichiers = ["8_modelisation/modeles/kmeans.joblib", "8_modelisation/modeles/scaler_kmeans.joblib",
            "8_modelisation/resultats/regroupement.xlsx", "8_modelisation/resultats/groupes.json",
            "8_modelisation/figures/choix_k.png", "8_modelisation/figures/carte_groupes.png"]
if J.complet:
    print("Fichiers créés :")
    for chemin in fichiers:
        print("  {:<52} {:>7.1f} Ko".format(chemin, os.path.getsize(chemin) / 1024))
else:
    print("Option --bloc : aucun fichier enregistré (seule l'exécution complète enregistre).")
