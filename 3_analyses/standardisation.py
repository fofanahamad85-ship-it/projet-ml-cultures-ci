import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import os

import matplotlib.pyplot as plt
import pandas as pd

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
parc = df.drop_duplicates(subset="id").reset_index(drop=True)
V = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
     "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
os.makedirs("4_figures", exist_ok=True)

# ------------------------------------------------------------ BLOC 1 : constat, des échelles très différentes
print("\n1. ÉCHELLES DES VARIABLES AVANT TRANSFORMATION")
echelles = pd.DataFrame({"min": parc[V].min(), "max": parc[V].max(),
                         "moyenne": parc[V].mean(), "ecart_type": parc[V].std()})
print(echelles.round(2))
print("La pluie varie", round(parc["pluviometrie_annuelle"].std() / parc["ph"].std()), "fois plus que le pH (en écart-type)")

# ------------------------------------------------------------ BLOC 2 : normalisation (Min-Max)
print("\n2. NORMALISATION MIN-MAX : x' = (x - min) / (max - min)")
mini, maxi = parc[V].min(), parc[V].max()
norm = (parc[V] - mini) / (maxi - mini)             # chaque variable ramenée entre 0 et 1
print(norm.describe().loc[["min", "25%", "50%", "75%", "max"]].round(3))
print("Pente : part des parcelles comprises entre 0 et 0,2 après normalisation :",
      round(100 * (norm["pente"] <= 0.2).mean(), 1), "%")

# ------------------------------------------------------------ BLOC 3 : standardisation (Z-score)
print("\n3. STANDARDISATION (Z-SCORE) : z = (x - moyenne) / écart-type")
moy, et = parc[V].mean(), parc[V].std()
stand = (parc[V] - moy) / et                         # moyenne 0, écart-type 1 pour chaque variable
print(stand.describe().loc[["mean", "std", "min", "max"]].round(3))

# ------------------------------------------------------------ BLOC 4 : comparaison visuelle
print("\n4. COMPARAISON VISUELLE -> figures/comparaison_mise_a_echelle.png")
fig, axes = plt.subplots(1, 3, figsize=(17, 5))
for ax, donnees, titre in ((axes[0], parc[V], "Données brutes"),
                           (axes[1], norm, "Normalisation Min-Max (0 à 1)"),
                           (axes[2], stand, "Standardisation Z-score (moyenne 0, écart-type 1)")):
    ax.boxplot([donnees[v] for v in V], medianprops=dict(color="black", linewidth=2),
               flierprops=dict(marker="o", markersize=2, markerfacecolor="black"))
    ax.set_xticks(range(1, len(V) + 1))
    ax.set_xticklabels(V, rotation=70, fontsize=8)
    ax.set_title(titre)
fig.tight_layout()
fig.savefig("4_figures/comparaison_mise_a_echelle.png", dpi=150)
plt.show()

# ------------------------------------------------------------ BLOC 5 : encodage de la saison (texte -> nombres)
print("\n5. ENCODAGE DE LA SAISON (ONE-HOT)")
saisons = pd.get_dummies(df["saison"], prefix="saison", dtype=int)   # une colonne 0/1 par saison
print(pd.concat([df[["id", "saison"]], saisons], axis=1).head(6))

# ------------------------------------------------------------ BLOC 6 : jeu de données standardisé
print("\n6. JEU DE DONNÉES STANDARDISÉ")
final = df[["id", "zone", "lat", "lon"]].copy()
final[V] = (df[V] - moy) / et                        # mêmes paramètres (moyenne, écart-type des parcelles)
final = pd.concat([final, saisons], axis=1)
final["culture_cible"] = df["culture_cible"]
print(final.head())
print("Dimensions :", final.shape)
parametres = pd.DataFrame({"moyenne": moy, "ecart_type": et})
with pd.ExcelWriter("1_donnees/finales/jeu_de_donnees_standardise.xlsx") as w:
    final.to_excel(w, sheet_name="donnees_standardisees", index=False)
    parametres.to_excel(w, sheet_name="parametres_standardisation")
print("Enregistré : jeu_de_donnees_standardise.xlsx")