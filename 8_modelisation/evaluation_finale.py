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
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix, f1_score,
                             top_k_accuracy_score)

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 25)
pd.set_option("display.max_rows", 40)

ENTREES = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
           "pluviometrie_annuelle", "altitude", "pente", "temperature_moy", "saison_petite_pluie"]
CIBLE = "culture_cible"
os.makedirs("8_modelisation/modeles", exist_ok=True)
os.makedirs("8_modelisation/resultats", exist_ok=True)
os.makedirs("8_modelisation/figures", exist_ok=True)


def scores(y_vrai, pred, proba, classes, donnees):
    """Les quatre mesures utilisées depuis l'étape 2."""
    acceptable = ((pred == donnees[CIBLE]) | (pred == donnees["culture_2"]) | (pred == donnees["culture_3"])).mean()
    return {"exactitude": accuracy_score(y_vrai, pred),
            "f1_macro": f1_score(y_vrai, pred, average="macro"),
            "top3": top_k_accuracy_score(y_vrai, proba, k=3, labels=classes),
            "acceptable": acceptable}


J.bloc(1)
# ------------------------------------------------------------ BLOC 1 : modèle final
print("\n1. MODÈLE FINAL")
with open("8_modelisation/resultats/modele_retenu.json", encoding="utf-8") as f:
    retenu = json.load(f)
print("Modèle retenu :", retenu["modele"], "| réglages :", retenu["reglages"])
entr = pd.read_excel("8_modelisation/donnees/entrainement.xlsx")
valid = pd.read_excel("8_modelisation/donnees/validation.xlsx")
apprentissage = pd.concat([entr, valid], ignore_index=True)   # entraînement + validation réunis
modele = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1,
                                **retenu["reglages"])
print("Les réglages sont fixés : on donne au modèle le plus d'exemples possible (entraînement + validation)")
print("avant l'examen final sur le test.")
modele.fit(apprentissage[ENTREES], apprentissage[CIBLE])
print("Lignes d'apprentissage :", len(apprentissage), "(", len(entr), "+", len(valid), ")")
print("Exactitude sur ces", len(apprentissage), "lignes :",
      round(accuracy_score(apprentissage[CIBLE], modele.predict(apprentissage[ENTREES])), 3))

J.bloc(2)
# ------------------------------------------------------------ BLOC 2 : évaluation unique sur le test
print("\n2. ÉVALUATION UNIQUE SUR LE JEU DE TEST")
test = pd.read_excel("8_modelisation/donnees/test.xlsx")    # seule lecture du test, pour mesurer uniquement
X_test, y_test = test[ENTREES], test[CIBLE]
print("Jeu de test :", len(test), "lignes,", test["id"].nunique(), "parcelles,", test["zone_geo"].nunique(),
      "zones géographiques jamais vues")
pred = modele.predict(X_test)
proba = modele.predict_proba(X_test)
final = scores(y_test, pred, proba, modele.classes_, test)
# modèle de référence : toujours la culture la plus fréquente de entraînement + validation
plus_frequente = apprentissage[CIBLE].value_counts().idxmax()
pred_ref = np.full(len(test), plus_frequente, dtype=object)
proba_ref = np.tile((apprentissage[CIBLE].value_counts(normalize=True)
                     .reindex(modele.classes_, fill_value=0)).to_numpy(), (len(test), 1))
reference = scores(y_test, pred_ref, proba_ref, modele.classes_, test)
optim = pd.read_excel("8_modelisation/resultats/resultats_optimisation.xlsx", sheet_name="3_avant_apres")
optim = optim[optim["modele"] == retenu["modele"]].set_index("mesure")["après"]
validation = {"exactitude": optim["exactitude_valid"], "f1_macro": optim["f1_macro_valid"],
              "top3": optim["top3_valid"], "acceptable": optim["acceptable_valid"]}
tableau_scores = pd.DataFrame({"test (modèle final)": final, "validation (étape 3, prog. 1)": validation,
                               "référence sur le test (" + plus_frequente + ")": reference})
print(tableau_scores.round(3))
print("Les scores du test sont proches de ceux de la validation : les réglages n'ont pas été sur-ajustés")
print("à la validation, et le modèle fait nettement mieux que la référence.")

J.bloc(3)
# ------------------------------------------------------------ BLOC 3 : matrice de confusion
print("\n3. MATRICE DE CONFUSION (LIGNES = VRAIE CULTURE, COLONNES = CULTURE PRÉDITE)")
cultures = list(modele.classes_)
matrice = pd.DataFrame(confusion_matrix(y_test, pred, labels=cultures), index=cultures, columns=cultures)
print("Bonnes prédictions (diagonale) :", int(np.trace(matrice.to_numpy())), "sur", len(test))
erreurs = matrice.stack()
erreurs = erreurs[(erreurs.index.get_level_values(0) != erreurs.index.get_level_values(1)) & (erreurs > 0)]
print("Les 8 confusions les plus fréquentes :")
for (vraie, predite), n in erreurs.sort_values(ascending=False, kind="stable").head(8).items():
    print("  {:<16} -> {:<16} : {}".format(vraie, predite, n))

fig, ax = plt.subplots(figsize=(11, 9.5))
image = ax.imshow(matrice.to_numpy(), cmap="Greys")
seuil = matrice.to_numpy().max() / 2
for i in range(len(cultures)):
    for j in range(len(cultures)):
        n = matrice.iat[i, j]
        if n > 0:                                     # nombres écrits seulement dans les cases non nulles
            ax.text(j, i, n, ha="center", va="center", fontsize=8, color="white" if n > seuil else "black")
ax.set_xticks(range(len(cultures)))
ax.set_xticklabels(cultures, rotation=60, ha="right", fontsize=8)
ax.set_yticks(range(len(cultures)))
ax.set_yticklabels(cultures, fontsize=8)
ax.set_xlabel("Culture prédite")
ax.set_ylabel("Vraie culture")
ax.set_title("Matrice de confusion sur le jeu de test (" + str(len(test)) + " lignes)")
fig.colorbar(image, ax=ax, shrink=0.8, label="Nombre de lignes")
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/matrice_confusion.png", dpi=150, facecolor="white")
plt.close(fig)

J.bloc(4)
# ------------------------------------------------------------ BLOC 4 : résultats par culture
print("\n4. RÉSULTATS PAR CULTURE (JEU DE TEST)")
rapport = pd.DataFrame(classification_report(y_test, pred, labels=cultures, output_dict=True,
                                             zero_division=0)).T.loc[cultures]
rapport.columns = ["precision", "rappel", "f1", "effectif"]
rapport["effectif"] = rapport["effectif"].astype(int)
rapport = rapport.sort_values(["f1", "effectif"], ascending=[False, False])
print(rapport.round(2))
print("Cultures jamais bien prédites (F1 = 0) :", ", ".join(rapport.index[rapport["f1"] == 0]))

fig, ax = plt.subplots(figsize=(9, 7))
barres = ax.barh(rapport.index, rapport["f1"], color="0.6", edgecolor="black", linewidth=0.6)
ax.bar_label(barres, labels=["n = " + str(n) for n in rapport["effectif"]], fontsize=8, padding=3)
ax.invert_yaxis()
ax.set_xlim(0, 1)
ax.set_xlabel("F1-score sur le jeu de test (n = effectif de la culture dans le test)")
ax.set_title("F1-score par culture")
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/f1_par_culture.png", dpi=150, facecolor="white")
plt.close(fig)

J.bloc(5)
# ------------------------------------------------------------ BLOC 5 : importance des variables
print("\n5. IMPORTANCE DES VARIABLES")
perm = permutation_importance(modele, X_test, y_test, scoring="f1_macro", n_repeats=10, random_state=42,
                              n_jobs=-1)
importance = pd.DataFrame({"gini": modele.feature_importances_,
                           "permutation": perm.importances_mean,
                           "permutation_ecart_type": perm.importances_std},
                          index=ENTREES).sort_values("permutation", ascending=False)
importance.index.name = "variable"
print(importance.round(3))
print("La permutation mesure la baisse réelle du F1 macro quand on mélange une variable au hasard sur le test.")
print("L'importance Gini favorise les variables continues aux nombreuses valeurs possibles, comme l'altitude,")
print("et sous-estime une variable 0/1 comme la saison.")

fig, ax = plt.subplots(figsize=(9, 6.5))
y_pos = np.arange(len(importance))
hauteur = 0.38
ax.barh(y_pos - hauteur / 2, importance["gini"], hauteur, color="white", edgecolor="black", linewidth=0.6,
        label="Importance Gini (interne à la forêt)")
ax.barh(y_pos + hauteur / 2, importance["permutation"], hauteur, xerr=importance["permutation_ecart_type"],
        color="0.4", edgecolor="black", linewidth=0.6, capsize=2,
        label="Importance par permutation (baisse du F1 macro sur le test)")
ax.set_yticks(y_pos)
ax.set_yticklabels(importance.index)
ax.invert_yaxis()
ax.set_xlabel("Importance")
ax.set_title("Importance des variables : Gini et permutation")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=1, frameon=True)
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/importance_variables.png", dpi=150, facecolor="white")
plt.close(fig)

J.bloc(6)
# ------------------------------------------------------------ BLOC 6 : enregistrement
print("\n6. ENREGISTREMENT")
if J.complet:
    joblib.dump(modele, "8_modelisation/modeles/modele_final.joblib")
if J.complet:                                        # enregistré seulement en exécution complète
    with pd.ExcelWriter("8_modelisation/resultats/evaluation_finale.xlsx") as w:
        tableau_scores.to_excel(w, sheet_name="scores")
        matrice.to_excel(w, sheet_name="confusion")
        rapport.to_excel(w, sheet_name="par_culture")
        importance.to_excel(w, sheet_name="importance")
fichiers = ["8_modelisation/modeles/modele_final.joblib", "8_modelisation/resultats/evaluation_finale.xlsx",
            "8_modelisation/figures/matrice_confusion.png", "8_modelisation/figures/f1_par_culture.png",
            "8_modelisation/figures/importance_variables.png"]
if J.complet:
    print("Fichiers créés :")
    for chemin in fichiers:
        print("  {:<52} {:>8.1f} Ko".format(chemin, os.path.getsize(chemin) / 1024))
else:
    print("Option --bloc : aucun fichier enregistré (seule l'exécution complète enregistre).")
