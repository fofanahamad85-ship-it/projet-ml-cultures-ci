import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)
df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
parc = df.drop_duplicates(subset="id").reset_index(drop=True)
V = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
     "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
os.makedirs("4_figures", exist_ok=True)

# ------------------------------------------------------------ BLOC 1 : matrice de corrélation
print("\n1. MATRICE DE CORRÉLATION DE SPEARMAN (sur les 1 142 parcelles)")
corr = parc[V].corr(method="spearman")           # coefficient de Spearman pour chaque paire de variables
print(corr.round(2))
fig, ax = plt.subplots(figsize=(9, 7.5))
im = ax.imshow(corr.abs(), cmap="Greys", vmin=0, vmax=1)   # plus la case est foncée, plus le lien est fort
ax.set_xticks(range(len(V)))
ax.set_xticklabels(V, rotation=70, fontsize=8)
ax.set_yticks(range(len(V)))
ax.set_yticklabels(V, fontsize=8)
for i in range(len(V)):
    for j in range(len(V)):
        ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7,
                color="white" if abs(corr.iloc[i, j]) > 0.6 else "black")
fig.colorbar(im, label="force du lien (valeur absolue)")
ax.set_title("Matrice de corrélation de Spearman")
fig.tight_layout()
fig.savefig("4_figures/matrice_correlation.png", dpi=150)
plt.show()

# ------------------------------------------------------------ BLOC 2 : paires les plus corrélées
print("\n2. PAIRES DE VARIABLES CLASSÉES PAR FORCE DU LIEN")
haut = np.triu(np.ones(corr.shape, dtype=bool), k=1)       # moitié haute de la matrice (chaque paire une fois)
paires = corr.where(haut).stack().rename("spearman").to_frame()
paires["pearson"] = parc[V].corr(method="pearson").where(haut).stack()
paires["force"] = pd.cut(paires["spearman"].abs(), [0, 0.4, 0.7, 1], labels=["faible", "modérée", "forte"])
paires = paires.reindex(paires["spearman"].abs().sort_values(ascending=False).index)
print(paires.head(12).round(2))
print("Paires fortes (|r| >= 0,7) :", int((paires["force"] == "forte").sum()),
      "; modérées :", int((paires["force"] == "modérée").sum()))


# ------------------------------------------------------------ BLOC 3 : causalité (corrélation partielle)
def correlation_partielle(x, y, controle):
    """Corrélation de Spearman entre x et y après avoir retiré l'effet des variables de « controle »."""
    rangs = parc[[x, y] + controle].rank()                 # Spearman = corrélation calculée sur les rangs
    Z = np.column_stack([np.ones(len(rangs))] + [rangs[c] for c in controle])
    reste_x = rangs[x] - Z @ np.linalg.lstsq(Z, rangs[x], rcond=None)[0]   # partie de x non expliquée
    reste_y = rangs[y] - Z @ np.linalg.lstsq(Z, rangs[y], rcond=None)[0]   # partie de y non expliquée
    return np.corrcoef(reste_x, reste_y)[0, 1]


print("\n3. CAUSALITÉ : LE LIEN RÉSISTE-T-IL QUAND ON RETIRE UNE TROISIÈME VARIABLE ?")
cas = [("matiere_organique", "altitude", ["pluviometrie_annuelle"]),
       ("altitude", "temperature_moy", ["lat"]),
       ("matiere_organique", "azote_N", ["pluviometrie_annuelle"]),
       ("pluviometrie_annuelle", "temperature_moy", ["lat", "altitude"]),
       ("pluviometrie_annuelle", "ph", ["lat"])]
for x, y, controle in cas:
    simple = parc[[x, y]].corr(method="spearman").iloc[0, 1]
    partielle = correlation_partielle(x, y, controle)
    print(f"  {x} / {y} : simple = {simple:+.2f} ; sans l'effet de {', '.join(controle)} = {partielle:+.2f}")


# ------------------------------------------------------------ BLOC 4 : pertinence par rapport à la culture cible
def eta2(donnees, v):
    """Part des différences de la variable v expliquée par la culture cible (0 = aucune, 1 = totale)."""
    groupes = donnees.groupby("culture_cible")[v]
    entre = (groupes.count() * (groupes.mean() - donnees[v].mean()) ** 2).sum()   # écarts entre cultures
    total = ((donnees[v] - donnees[v].mean()) ** 2).sum()                         # écarts totaux
    return entre / total


print("\n4. PERTINENCE DES VARIABLES (ÊTA CARRÉ) PAR SAISON")
pert = pd.DataFrame({s: [eta2(df[df["saison"] == s], v) for v in V] for s in df["saison"].unique()}, index=V)
print(pert.round(2).sort_values("grande_pluie", ascending=False))

# ------------------------------------------------------------ BLOC 5 : décision sur la saison sèche
print("\n5. RETRAIT DE LA SAISON SÈCHE (variables non pertinentes : êta carré <= 0,06)")
avant = df["culture_cible"].value_counts()
garde = df[df["saison"] != "saison_seche"].reset_index(drop=True)
apres = garde["culture_cible"].value_counts()
print("Lignes avant :", len(df), "; après :", len(garde), "; parcelles conservées :", garde["id"].nunique())
print("Cultures représentées :", garde["culture_cible"].nunique())
print("Déséquilibre (plus fréquente / moins fréquente) : avant", round(avant.max() / avant.min(), 1),
      "; après", round(apres.max() / apres.min(), 1))
print(apres)

# ------------------------------------------------------------ BLOC 6 : propriétés iSDA supplémentaires
print("\n6. PROPRIÉTÉS iSDA SUPPLÉMENTAIRES : SONT-ELLES REDONDANTES ?")
autres = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="autres_proprietes_sol")
num = [c for c in autres.columns if c not in ("id", "texture_class")]
tout = parc[["id"] + V].merge(autres, on="id")
c_autres = tout[num + V].corr(method="spearman").loc[num, V]
bilan = pd.DataFrame({"variable_la_plus_liee": c_autres.abs().idxmax(axis=1),
                      "spearman": [c_autres.loc[n, c_autres.abs().loc[n].idxmax()] for n in num]})
print(bilan.round(2).sort_values("spearman", key=abs, ascending=False))
print("Classes de texture :", autres["texture_class"].value_counts().to_dict())

# ------------------------------------------------------------ BLOC 7 : jeu de données retenu pour le modèle
print("\n7. JEU DE DONNÉES RETENU POUR LE MODÈLE")
moy, et = parc[V].mean(), parc[V].std()                    # paramètres de standardisation (chapitre 5)
modele = garde[["id", "zone", "lat", "lon"]].copy()
modele[V] = (garde[V] - moy) / et
# il ne reste que 2 saisons : une seule colonne suffit (1 = petite saison, 0 = grande saison).
# Garder les deux colonnes serait redondant : l'une vaut toujours 1 moins l'autre (corrélation de -1).
modele["saison_petite_pluie"] = (garde["saison"] == "petite_pluie").astype(int)
modele["culture_cible"] = garde["culture_cible"]
print("Dimensions :", modele.shape)
print("Entrées du modèle :", V + ["saison_petite_pluie"])
modele.to_excel("1_donnees/finales/jeu_de_donnees_modele.xlsx", index=False)
print("Enregistré : jeu_de_donnees_modele.xlsx")