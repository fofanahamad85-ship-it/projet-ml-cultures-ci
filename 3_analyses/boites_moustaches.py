import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import pandas as pd
import matplotlib.pyplot as plt          # bibliothèque des graphiques

df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
parc = df.drop_duplicates(subset="id")   # une ligne par parcelle

V = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
     "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
UNITES = {"ph": "", "matiere_organique": "%", "azote_N": "g/kg", "phosphore_P": "mg/kg",
          "potassium_K": "cmol/kg", "retention_eau_CRE": "%", "pluviometrie_annuelle": "mm/an",
          "altitude": "m", "pente": "%", "temperature_moy": "°C"}

os.makedirs("4_figures", exist_ok=True)    # crée le dossier des figures s'il n'existe pas

print("\n1. BOÎTE À MOUSTACHES DU pH")
plt.figure(figsize=(5, 6))
plt.boxplot(parc["ph"], medianprops=dict(color="black", linewidth=2))
plt.title("Boîte à moustaches du pH (n = %d parcelles)" % len(parc))
plt.ylabel("pH")
plt.xticks([])
plt.savefig("4_figures/boxplot_ph.png", dpi=150)   # enregistre l'image
plt.show()                                          # ouvre la fenêtre du graphique

print("\n2. BOÎTES À MOUSTACHES DES 10 VARIABLES")
fig, axes = plt.subplots(2, 5, figsize=(16, 7))       # 2 lignes x 5 colonnes de graphiques
for ax, v in zip(axes.ravel(), V):                    # une boîte par variable
    ax.boxplot(parc[v], medianprops=dict(color="black", linewidth=2),
               flierprops=dict(marker="o", markersize=3, markerfacecolor="black"))
    ax.set_title(f"{v}\n({UNITES[v]})" if UNITES[v] else v, fontsize=10)
    ax.set_xticks([])
fig.suptitle("Boîtes à moustaches des variables des parcelles (n = %d)" % len(parc))
fig.tight_layout()
fig.savefig("4_figures/boxplots_variables.png", dpi=150)
plt.show()

print("\n3. VALEURS HORS MOUSTACHES (RÈGLE IQR)")
resultats = []
for v in V:
    q1 = parc[v].quantile(0.25)               # bas de la boîte
    q3 = parc[v].quantile(0.75)               # haut de la boîte
    iqr = q3 - q1                             # hauteur de la boîte
    borne_basse = q1 - 1.5 * iqr              # limite basse des moustaches
    borne_haute = q3 + 1.5 * iqr              # limite haute des moustaches
    hors = parc[(parc[v] < borne_basse) | (parc[v] > borne_haute)]
    resultats.append({"variable": v, "Q1": q1, "Q3": q3, "IQR": round(iqr, 3),
                      "borne_basse": round(borne_basse, 3), "borne_haute": round(borne_haute, 3),
                      "nb_hors": len(hors), "part_%": round(100 * len(hors) / len(parc), 1)})
print(pd.DataFrame(resultats).to_string(index=False))

print("\n4. EXAMEN DES VALEURS HORS MOUSTACHES")
print("Les 5 pentes les plus fortes :")
print(parc.nlargest(5, "pente")[["id", "zone", "lat", "lon", "altitude", "pente"]].to_string(index=False))
print("\nLes 5 pluviométries les plus fortes :")
print(parc.nlargest(5, "pluviometrie_annuelle")[["id", "zone", "lat", "lon", "pluviometrie_annuelle"]].to_string(index=False))
print("\nLes 5 altitudes les plus élevées :")
print(parc.nlargest(5, "altitude")[["id", "zone", "lat", "lon", "altitude"]].to_string(index=False))
print("\nLes pH les plus bas :")
print(parc.nsmallest(5, "ph")[["id", "zone", "lat", "lon", "ph"]].to_string(index=False))
