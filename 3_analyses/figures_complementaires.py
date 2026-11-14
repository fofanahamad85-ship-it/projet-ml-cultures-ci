"""
Figures complémentaires du rapport :
  - une boîte à moustaches par variable (10 figures)
  - répartition de la culture cible, avant et après le retrait de la saison sèche
  - carte de la culture cible en grande saison des pluies
"""
import json
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt

import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
parc = df.drop_duplicates(subset="id")
V = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
     "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
NOMS = {"ph": "pH", "matiere_organique": "Matière organique (%)", "azote_N": "Azote total (g/kg)",
        "phosphore_P": "Phosphore (mg/kg)", "potassium_K": "Potassium (cmol/kg)",
        "retention_eau_CRE": "Rétention en eau (%)", "pluviometrie_annuelle": "Pluviométrie annuelle (mm/an)",
        "altitude": "Altitude (m)", "pente": "Pente (%)", "temperature_moy": "Température moyenne (°C)"}
os.makedirs("4_figures/boxplots", exist_ok=True)

# 1. Une boîte à moustaches par variable
for v in V:
    fig, ax = plt.subplots(figsize=(4.2, 5))
    ax.boxplot(parc[v], widths=0.45, medianprops=dict(color="black", linewidth=2),
               flierprops=dict(marker="o", markersize=3, markerfacecolor="black"))
    ax.set_ylabel(NOMS[v])
    ax.set_xticks([])
    ax.set_title(NOMS[v], fontsize=11)
    fig.tight_layout()
    fig.savefig(f"4_figures/boxplots/boxplot_{v}.png", dpi=150)
    plt.close(fig)

# 2. Répartition de la culture cible avant et après le retrait de la saison sèche
avant = df["culture_cible"].value_counts()
apres = df[df["saison"] != "saison_seche"]["culture_cible"].value_counts().reindex(avant.index, fill_value=0)
fig, ax = plt.subplots(figsize=(10, 6))
y = range(len(avant))
ax.barh([i + 0.2 for i in y], avant.values, height=0.4, color="0.75", label="Toutes saisons (2 944 lignes)")
ax.barh([i - 0.2 for i in y], apres.values, height=0.4, color="0.2", label="Sans la saison sèche (1 812 lignes)")
ax.set_yticks(list(y))
ax.set_yticklabels(avant.index)
ax.invert_yaxis()
ax.set_xlabel("Nombre de lignes")
ax.legend(loc="lower right")
ax.set_title("Répartition de la culture cible")
fig.tight_layout()
fig.savefig("4_figures/repartition_cultures.png", dpi=150)
plt.close(fig)

# 3. Carte de la culture cible en grande saison des pluies
gp = df[df["saison"] == "grande_pluie"]
contour = json.load(open("1_donnees/contour_cote_divoire.geojson", encoding="utf-8"))
coords = contour["features"][0]["geometry"]["coordinates"][0]
fig, ax = plt.subplots(figsize=(11.5, 8))
ax.plot([c[0] for c in coords], [c[1] for c in coords], color="black", linewidth=0.8)
marqueurs = ["o", "s", "^", "D", "v", "P", "X", "*", "<", ">"]
gris = ["0.0", "0.45", "0.75"]
for i, (culture, groupe) in enumerate(gp.groupby("culture_cible")):
    ax.scatter(groupe["lon"], groupe["lat"], s=16, marker=marqueurs[i % 10],
               facecolor=gris[i // 10] if i // 10 < 2 else "white", edgecolor="black", linewidth=0.4,
               label=f"{culture} ({len(groupe)})")
ax.set_xlabel("Longitude")
ax.set_ylabel("Latitude")
ax.set_aspect("equal")
ax.legend(fontsize=8, ncol=1, loc="upper left", bbox_to_anchor=(1.01, 1), title="Culture cible (lignes)")
ax.set_title("Culture cible en grande saison des pluies")
fig.tight_layout()
fig.savefig("4_figures/carte_cultures_cibles.png", dpi=150)
plt.close(fig)
print("Figures enregistrées dans 4_figures/")
