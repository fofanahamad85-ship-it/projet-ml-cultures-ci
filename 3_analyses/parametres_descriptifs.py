import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import pandas as pd                      # bibliothèque de manipulation des tableaux

pd.set_option("display.width", 160)      # affichage plus large dans le terminal
pd.set_option("display.max_columns", 20) # affiche jusqu'à 20 colonnes

# Lecture du jeu de données (feuille « donnees » du fichier Excel)
df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")

# Une parcelle apparaît une fois par saison : pour les variables du sol, du climat
# et du relief, on garde une seule ligne par parcelle
parc = df.drop_duplicates(subset="id")

# Liste des variables numériques étudiées
V = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
     "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]

print("\n1. DIMENSIONS")
print("Tableau complet (lignes, colonnes) :", df.shape)
print("Nombre de parcelles distinctes :", len(parc))

print("\n2. TYPES DES COLONNES")
print(df.dtypes)
print("\n3. VALEURS MANQUANTES PAR COLONNE")
print(df.isna().sum())

print("\n4. DOUBLONS")
print("Lignes identiques :", df.duplicated().sum())
print("Même parcelle et même saison :", df.duplicated(subset=["id", "saison"]).sum())

print("\n5. NOMBRE DE VALEURS DIFFÉRENTES")
print(parc[V].nunique())

print("\n6. MINIMUM ET MAXIMUM")
print("Minimum :\n", parc[V].min())
print("Maximum :\n", parc[V].max())
print("Exemple, pH : min =", parc["ph"].min(), "; max =", parc["ph"].max())

print("\n7. MOYENNE")
print(parc[V].mean().round(2))

print("\n8. MÉDIANE")
print(parc[V].median())

print("\n9. QUARTILES")
print("Q1 (25 %) :\n", parc[V].quantile(0.25))
print("Q3 (75 %) :\n", parc[V].quantile(0.75))

print("\n10. MODE (valeur la plus fréquente)")
print(parc[V].mode().iloc[0])
k_mode = parc["potassium_K"].mode()[0]
print("Parcelles ayant exactement K =", k_mode, ":", (parc["potassium_K"] == k_mode).sum())

print("\n11. ÉTENDUE (max - min)")
print((parc[V].max() - parc[V].min()).round(2))

print("\n12. ÉCART-TYPE")
print(parc[V].std().round(2))

print("\n13. ÉCART INTERQUARTILE (IQR = Q3 - Q1)")
iqr = parc[V].quantile(0.75) - parc[V].quantile(0.25)
print(iqr.round(3))

print("\n14. COEFFICIENT DE VARIATION (%)")
cv = parc[V].std() / parc[V].mean() * 100
print(cv.round(1).sort_values())

print("\n15. ASYMÉTRIE")
print(parc[V].skew().round(2))

print("\n16. RÉSUMÉ GLOBAL")
print(parc[V].describe().round(2))

print("\n17. NOMBRE DE MODALITÉS")
print("Saisons :", df["saison"].nunique(), "; cultures :", df["culture_cible"].nunique())

print("\n18. EFFECTIFS ET FRÉQUENCES")
print(df["saison"].value_counts())
print((df["saison"].value_counts(normalize=True) * 100).round(1))
print(df["culture_cible"].value_counts())
print((df["culture_cible"].value_counts(normalize=True) * 100).round(1))

print("\n19. MODE ET DÉSÉQUILIBRE")
rep = df["culture_cible"].value_counts()
print("Culture la plus fréquente :", df["culture_cible"].mode()[0])
print("Rapport plus fréquente / moins fréquente :", round(rep.max() / rep.min(), 1))

print("\n20. CULTURE CIBLE PAR SAISON")
print(pd.crosstab(df["culture_cible"], df["saison"]))