import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from journal_sortie import Journal
J = Journal(__file__)                                # journal de sortie et option --bloc N
import json
import time
import warnings
warnings.filterwarnings("ignore")                    # avertissements non bloquants masqués pour une sortie lisible

import matplotlib
matplotlib.use("Agg")                                # figures enregistrées sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, top_k_accuracy_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)
pd.set_option("display.max_colwidth", 80)

ENTREES = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
           "pluviometrie_annuelle", "altitude", "pente", "temperature_moy", "saison_petite_pluie"]
CIBLE = "culture_cible"
OPTIMISES = ["random_forest", "svm", "regression_logistique"]
os.makedirs("8_modelisation/resultats", exist_ok=True)
os.makedirs("8_modelisation/figures", exist_ok=True)

J.bloc(1)
# ------------------------------------------------------------ BLOC 1 : validation croisée des modèles de l'étape 2
print("\n1. VALIDATION CROISÉE DES MODÈLES DE L'ÉTAPE 2")
entr = pd.read_excel("8_modelisation/donnees/entrainement.xlsx")
valid = pd.read_excel("8_modelisation/donnees/validation.xlsx")
# le jeu de test n'est PAS lu ici : il est réservé à l'évaluation finale
X_entr, y_entr, groupes = entr[ENTREES], entr[CIBLE], entr["zone_geo"]
X_valid, y_valid = valid[ENTREES], valid[CIBLE]
print("Entraînement :", X_entr.shape, "| validation :", X_valid.shape, "| zones géographiques (entraînement) :",
      groupes.nunique())
cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
print("Une seule validation dépend d'un seul tirage de zones ; la validation croisée répète l'évaluation sur")
print("5 découpages différents des zones de l'entraînement, ce qui donne un score plus fiable et son incertitude.\n")
modeles_etape2 = {
    "regression_logistique": LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced", random_state=42),
    "knn": KNeighborsClassifier(n_neighbors=7, weights="distance"),
    "arbre_decision": DecisionTreeClassifier(max_depth=8, min_samples_leaf=5, class_weight="balanced",
                                             random_state=42),
    "random_forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced",
                                            n_jobs=-1, random_state=42),
    "svm": SVC(C=10, kernel="rbf", gamma="scale", class_weight="balanced", probability=True, random_state=42),
}
lignes_cv = []
for nom, modele in modeles_etape2.items():
    scores = cross_val_score(modele, X_entr, y_entr, groups=groupes, cv=cv, scoring="f1_macro", n_jobs=-1)
    lignes_cv.append({"modele": nom, **{"pli_" + str(k + 1): s for k, s in enumerate(scores)},
                      "moyenne": scores.mean(), "ecart_type": scores.std()})
cv_avant = pd.DataFrame(lignes_cv).set_index("modele")
print("F1 macro en validation croisée (5 plis, réglages de l'étape 2) :")
print(cv_avant.round(3))

J.bloc(2)
# ------------------------------------------------------------ BLOC 2 : recherche des meilleurs réglages
print("\n2. RECHERCHE DES MEILLEURS RÉGLAGES (GRIDSEARCHCV)")
recherches = {
    "random_forest": (RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42),
                      {"max_depth": [6, 10, 14, None], "min_samples_leaf": [1, 3, 8],
                       "max_features": ["sqrt", 0.5]}),
    "svm": (SVC(kernel="rbf", class_weight="balanced", probability=True, random_state=42),
            {"C": [0.3, 1, 3, 10], "gamma": ["scale", 0.03, 0.3]}),
    "regression_logistique": (LogisticRegression(max_iter=3000, class_weight="balanced", random_state=42),
                              {"C": [0.03, 0.1, 0.3, 1, 3, 10]}),
}
meilleurs, lignes_gs, cv_apres = {}, [], {}
for nom, (modele, grille) in recherches.items():
    debut = time.perf_counter()
    gs = GridSearchCV(modele, grille, cv=cv, scoring="f1_macro", n_jobs=-1)
    gs.fit(X_entr, y_entr, groups=groupes)          # mêmes 5 découpages par zones géographiques
    duree = time.perf_counter() - debut
    meilleurs[nom] = gs
    cv_apres[nom] = (gs.best_score_, gs.cv_results_["std_test_score"][gs.best_index_])
    lignes_gs.append({"modele": nom, "combinaisons": len(gs.cv_results_["params"]),
                      "meilleurs_reglages": str(gs.best_params_), "f1_macro_cv": gs.best_score_,
                      "ecart_type_cv": cv_apres[nom][1], "duree_s": duree})
    print("  {:<22} {:>3} combinaisons | meilleurs réglages : {} | F1 macro CV = {:.3f} | {:.1f} s".format(
        nom, len(gs.cv_results_["params"]), gs.best_params_, gs.best_score_, duree))
recherche = pd.DataFrame(lignes_gs).set_index("modele")

J.bloc(3)
# ------------------------------------------------------------ BLOC 3 : avant / après optimisation
print("\n3. AVANT / APRÈS OPTIMISATION (ENTRAÎNEMENT ET VALIDATION)")
avant = pd.read_excel("8_modelisation/resultats/resultats_etape2.xlsx", index_col="modele")
lignes_ap = []
for nom in OPTIMISES:
    modele = meilleurs[nom].best_estimator_           # GridSearchCV le réentraîne sur tout l'entraînement
    pred_entr, pred_valid = modele.predict(X_entr), modele.predict(X_valid)
    acceptable = ((pred_valid == valid[CIBLE]) | (pred_valid == valid["culture_2"])
                  | (pred_valid == valid["culture_3"])).mean()
    apres = {"exactitude_entr": accuracy_score(y_entr, pred_entr),
             "exactitude_valid": accuracy_score(y_valid, pred_valid),
             "f1_macro_valid": f1_score(y_valid, pred_valid, average="macro"),
             "top3_valid": top_k_accuracy_score(y_valid, modele.predict_proba(X_valid), k=3,
                                                labels=modele.classes_),
             "acceptable_valid": acceptable}
    apres["ecart_exactitude"] = apres["exactitude_entr"] - apres["exactitude_valid"]
    for mesure, valeur in apres.items():
        lignes_ap.append({"modele": nom, "mesure": mesure, "avant (étape 2)": avant.loc[nom, mesure],
                          "après": valeur})
comparaison = pd.DataFrame(lignes_ap)
comparaison["différence"] = comparaison["après"] - comparaison["avant (étape 2)"]
print(comparaison.set_index(["modele", "mesure"]).round(3))
print()
for nom in OPTIMISES:
    e = comparaison[(comparaison["modele"] == nom) & (comparaison["mesure"] == "ecart_exactitude")].iloc[0]
    verdict = "a diminué" if e["après"] < e["avant (étape 2)"] else "n'a pas diminué"
    print("  {:<22} écart entraînement - validation : {:.3f} -> {:.3f} : le surapprentissage {}".format(
        nom, e["avant (étape 2)"], e["après"], verdict))

J.bloc(4)
# ------------------------------------------------------------ BLOC 4 : choix du modèle final
print("\n4. CHOIX DU MODÈLE FINAL")
print("Critère principal : meilleur F1 macro moyen en validation croisée (plus fiable que la seule validation).")
classement = pd.DataFrame({
    "f1_macro_cv": [cv_apres[n][0] if n in cv_apres else cv_avant.loc[n, "moyenne"] for n in cv_avant.index],
    "ecart_type_cv": [cv_apres[n][1] if n in cv_apres else cv_avant.loc[n, "ecart_type"] for n in cv_avant.index],
    "reglages": [("optimisés : " + str(meilleurs[n].best_params_)) if n in meilleurs else "étape 2"
                 for n in cv_avant.index]}, index=cv_avant.index).sort_values("f1_macro_cv", ascending=False)
print(classement.round(3))
retenu = classement.index[0]
reglages = meilleurs[retenu].best_params_ if retenu in meilleurs else modeles_etape2[retenu].get_params()
ligne = comparaison[comparaison["modele"] == retenu].set_index("mesure")["après"] if retenu in meilleurs else None
print("\nModèle retenu :", retenu, "| réglages :", reglages)
print("Justification :")
print("  - F1 macro : {:.3f} en validation croisée, le meilleur des modèles testés".format(classement.loc[retenu, "f1_macro_cv"]))
if ligne is not None:
    print("  - Top 3 : la vraie culture est parmi ses 3 propositions dans {:.1f} % des parcelles de validation".format(
        100 * ligne["top3_valid"]))
    print("  - Surapprentissage : écart entraînement - validation de {:.3f} (contre {:.3f} à l'étape 2)".format(
        ligne["ecart_exactitude"], avant.loc[retenu, "ecart_exactitude"]))

if J.complet:                                        # enregistré seulement en exécution complète
    with pd.ExcelWriter("8_modelisation/resultats/resultats_optimisation.xlsx") as w:
        cv_avant.to_excel(w, sheet_name="1_validation_croisee")
        recherche.to_excel(w, sheet_name="2_recherche_reglages")
        comparaison.to_excel(w, sheet_name="3_avant_apres", index=False)
        classement.to_excel(w, sheet_name="4_classement")
if J.complet:                                        # enregistré seulement en exécution complète
    with open("8_modelisation/resultats/modele_retenu.json", "w", encoding="utf-8") as f:
        json.dump({"modele": retenu, "reglages": reglages,
                   "f1_macro_cv": round(float(classement.loc[retenu, "f1_macro_cv"]), 4)},
                  f, ensure_ascii=False, indent=2, default=str)

# figure a : F1 macro en validation croisée, avant et après optimisation
noms = list(cv_avant.index)
fig, ax = plt.subplots(figsize=(10, 5.5))
largeur = 0.38
x_pos = np.arange(len(noms))
b1 = ax.bar(x_pos - largeur / 2, cv_avant["moyenne"], largeur, yerr=cv_avant["ecart_type"], capsize=4,
            color="white", edgecolor="black", linewidth=0.6, label="Réglages de l'étape 2")
apres_moy = [cv_apres[n][0] if n in cv_apres else np.nan for n in noms]
apres_et = [cv_apres[n][1] if n in cv_apres else 0 for n in noms]
b2 = ax.bar(x_pos + largeur / 2, apres_moy, largeur, yerr=apres_et, capsize=4, color="0.6", hatch="///",
            edgecolor="black", linewidth=0.6, label="Après optimisation (GridSearchCV)")
ax.bar_label(b1, fmt="%.3f", fontsize=7, padding=2, label_type="center")
ax.bar_label(b2, labels=["" if np.isnan(v) else "%.3f" % v for v in apres_moy], fontsize=7, label_type="center",
             bbox=dict(facecolor="white", edgecolor="none", pad=1))   # fond blanc : lisible sur les hachures
ax.set_xticks(x_pos)
ax.set_xticklabels(noms, rotation=15, ha="right")
ax.set_ylabel("F1 macro (moyenne sur 5 plis)")
ax.set_title("Validation croisée par zones géographiques : F1 macro moyen et écart-type")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=True)
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/validation_croisee.png", dpi=150, facecolor="white")
plt.close(fig)

# figure b : exactitude entraînement et validation avant / après
fig, ax = plt.subplots(figsize=(10, 5.5))
largeur = 0.2
x_pos = np.arange(len(OPTIMISES))
series = [("exactitude_entr", "avant (étape 2)", "Entraînement, avant", "white", ""),
          ("exactitude_entr", "après", "Entraînement, après", "0.85", "..."),
          ("exactitude_valid", "avant (étape 2)", "Validation, avant", "0.55", "///"),
          ("exactitude_valid", "après", "Validation, après", "black", "")]
for k, (mesure, quand, etiquette, couleur, hachure) in enumerate(series):
    valeurs = [comparaison[(comparaison["modele"] == n) & (comparaison["mesure"] == mesure)][quand].iloc[0]
               for n in OPTIMISES]
    barres = ax.bar(x_pos + (k - 1.5) * largeur, valeurs, largeur, color=couleur, edgecolor="black",
                    hatch=hachure, linewidth=0.6, label=etiquette)
    ax.bar_label(barres, fmt="%.2f", fontsize=7, padding=2)
ax.set_xticks(x_pos)
ax.set_xticklabels(OPTIMISES)
ax.set_ylim(0, 1.1)
ax.set_ylabel("Exactitude")
ax.set_title("Exactitude avant et après optimisation")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4, frameon=True)
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/avant_apres_optimisation.png", dpi=150, facecolor="white")
plt.close(fig)

fichiers = ["8_modelisation/resultats/resultats_optimisation.xlsx", "8_modelisation/resultats/modele_retenu.json",
            "8_modelisation/figures/validation_croisee.png", "8_modelisation/figures/avant_apres_optimisation.png"]
if J.complet:
    print("\nFichiers créés :")
    for chemin in fichiers:
        print("  {:<56} {:>7.1f} Ko".format(chemin, os.path.getsize(chemin) / 1024))
else:
    print("Option --bloc : aucun fichier enregistré (seule l'exécution complète enregistre).")
