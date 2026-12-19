import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from journal_sortie import Journal
J = Journal(__file__)                                # journal de sortie et option --bloc N
import time
import warnings
warnings.filterwarnings("ignore")                    # avertissements non bloquants masqués pour une sortie lisible

import joblib
import matplotlib
matplotlib.use("Agg")                                # figures enregistrées sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, top_k_accuracy_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)
pd.set_option("display.max_colwidth", 70)

ENTREES = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
           "pluviometrie_annuelle", "altitude", "pente", "temperature_moy", "saison_petite_pluie"]
CIBLE = "culture_cible"
os.makedirs("8_modelisation/modeles", exist_ok=True)
os.makedirs("8_modelisation/resultats", exist_ok=True)
os.makedirs("8_modelisation/figures", exist_ok=True)

J.bloc(1)
# ------------------------------------------------------------ BLOC 1 : chargement
print("\n1. CHARGEMENT DES JEUX D'ENTRAÎNEMENT ET DE VALIDATION")
entr = pd.read_excel("8_modelisation/donnees/entrainement.xlsx")
valid = pd.read_excel("8_modelisation/donnees/validation.xlsx")
# le jeu de test n'est PAS lu ici : il est réservé à l'évaluation finale (étape 3)
X_entr, y_entr = entr[ENTREES], entr[CIBLE]
X_valid, y_valid = valid[ENTREES], valid[CIBLE]
print("Entraînement : X", X_entr.shape, "| y", y_entr.shape)
print("Validation   : X", X_valid.shape, "| y", y_valid.shape)
print("Jeu de test : non chargé (réservé à l'étape 3)")
print("Variables d'entrée (", len(ENTREES), ") :", ", ".join(ENTREES))

J.bloc(2)
# ------------------------------------------------------------ BLOC 2 : modèles candidats
print("\n2. MODÈLES CANDIDATS ET HYPERPARAMÈTRES DE DÉPART")
modeles = {
    "reference": DummyClassifier(strategy="most_frequent"),
    "regression_logistique": LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced", random_state=42),
    "knn": KNeighborsClassifier(n_neighbors=7, weights="distance"),
    "arbre_decision": DecisionTreeClassifier(max_depth=8, min_samples_leaf=5, class_weight="balanced",
                                             random_state=42),
    "random_forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced",
                                            n_jobs=-1, random_state=42),
    "svm": SVC(C=10, kernel="rbf", gamma="scale", class_weight="balanced", probability=True, random_state=42),
}
presentation = pd.DataFrame([
    ["reference", "Prédit toujours la culture la plus fréquente", "strategy=most_frequent",
     "Point de comparaison minimal"],
    ["regression_logistique", "Combinaison linéaire des variables, une par culture", "C=1.0, max_iter=2000",
     "Simple et explicable (baseline du cours)"],
    ["knn", "Vote des 7 parcelles les plus proches", "n_neighbors=7, weights=distance",
     "Profite de la standardisation"],
    ["arbre_decision", "Suite de questions oui/non sur les variables", "max_depth=8, min_samples_leaf=5",
     "Règles lisibles, profondeur limitée"],
    ["random_forest", "Vote de 300 arbres construits au hasard", "n_estimators=300, min_samples_leaf=2",
     "Ensemble d'arbres, robuste"],
    ["svm", "Frontière non linéaire à marge maximale", "C=10, kernel=rbf, gamma=scale",
     "Gère des frontières complexes"],
], columns=["modele", "idee", "hyperparametres", "raison"]).set_index("modele")
print(presentation)
print("random_state=42 partout où il existe ; class_weight=balanced pour la régression logistique,")
print("l'arbre, la forêt et le SVM.")
compte = y_entr.value_counts()
print("class_weight=balanced donne plus de poids aux cultures rares (", compte.idxmin(), compte.min(),
      "lignes ) qu'aux fréquentes (", compte.idxmax(), compte.max(), "lignes ),")
print("pour corriger le déséquilibre des cultures noté à l'étape 1.")

J.bloc(3)
# ------------------------------------------------------------ BLOC 3 : entraînement
print("\n3. ENTRAÎNEMENT (SUR LE JEU D'ENTRAÎNEMENT UNIQUEMENT)")
temps = {}
for nom, modele in modeles.items():
    debut = time.perf_counter()
    modele.fit(X_entr, y_entr)
    temps[nom] = time.perf_counter() - debut
    print("  {:<24} entraîné en {:>7.3f} s".format(nom, temps[nom]))

J.bloc(4)
# ------------------------------------------------------------ BLOC 4 : premiers résultats
print("\n4. PREMIERS RÉSULTATS (ENTRAÎNEMENT ET VALIDATION)")
lignes = []
for nom, modele in modeles.items():
    pred_entr = modele.predict(X_entr)
    pred_valid = modele.predict(X_valid)
    proba_valid = modele.predict_proba(X_valid)
    # prédiction acceptable : la culture prédite fait partie des 3 cultures les plus adaptées selon GAEZ
    acceptable = ((pred_valid == valid[CIBLE]) | (pred_valid == valid["culture_2"])
                  | (pred_valid == valid["culture_3"])).mean()
    exact_entr = accuracy_score(y_entr, pred_entr)
    exact_valid = accuracy_score(y_valid, pred_valid)
    lignes.append({
        "modele": nom,
        "exactitude_entr": exact_entr,
        "exactitude_valid": exact_valid,
        "f1_macro_entr": f1_score(y_entr, pred_entr, average="macro"),
        "f1_macro_valid": f1_score(y_valid, pred_valid, average="macro"),
        "top3_valid": top_k_accuracy_score(y_valid, proba_valid, k=3, labels=modele.classes_),
        "acceptable_valid": acceptable,
        "ecart_exactitude": exact_entr - exact_valid,
        "temps_s": temps[nom]})
resultats = pd.DataFrame(lignes).set_index("modele").sort_values("f1_macro_valid", ascending=False)
resultats["commentaire"] = np.where(resultats["ecart_exactitude"] > 0.30, "surapprentissage fort", "")
print("Exactitude : part des parcelles où la culture prédite est la bonne.")
print("F1 macro : moyenne des F1 des 20 cultures, chaque culture compte autant.")
print("Top 3 : la vraie culture est parmi les 3 cultures les plus probables du modèle.")
print("Acceptable : la culture prédite est culture_cible, culture_2 ou culture_3 (3 meilleures selon GAEZ).")
print("Écart : exactitude entraînement - exactitude validation (> 0,30 : surapprentissage fort).\n")
print(resultats.drop(columns="temps_s").round(3))
meilleur = resultats.index[0]
print("\nMeilleur modèle en F1 macro (validation) :", meilleur,
      "| F1 =", round(resultats.loc[meilleur, "f1_macro_valid"], 3),
      "| top 3 =", round(resultats.loc[meilleur, "top3_valid"], 3))

J.bloc(5)
# ------------------------------------------------------------ BLOC 5 : enregistrement
print("\n5. ENREGISTREMENT")
fichiers = []
for nom, modele in modeles.items():
    chemin = "8_modelisation/modeles/" + nom + ".joblib"
    if J.complet:
        joblib.dump(modele, chemin)
    fichiers.append(chemin)
if J.complet:
    resultats.to_excel("8_modelisation/resultats/resultats_etape2.xlsx")
fichiers.append("8_modelisation/resultats/resultats_etape2.xlsx")

# figure a : comparaison des modèles
ordre = list(modeles)                                # même ordre que le bloc 2, de la référence au SVM
mesures = [("exactitude_entr", "Exactitude entraînement", "white", ""),
           ("exactitude_valid", "Exactitude validation", "0.6", "///"),
           ("top3_valid", "Top 3 validation", "black", "")]
fig, ax = plt.subplots(figsize=(11, 5.5))
largeur = 0.27
x_pos = np.arange(len(ordre))
for k, (col, etiquette, couleur, hachure) in enumerate(mesures):
    valeurs = resultats.loc[ordre, col]
    barres = ax.bar(x_pos + (k - 1) * largeur, valeurs, largeur, color=couleur, edgecolor="black",
                    hatch=hachure, linewidth=0.6, label=etiquette)
    ax.bar_label(barres, fmt="%.2f", fontsize=7, padding=2)
ax.set_xticks(x_pos)
ax.set_xticklabels(ordre, rotation=20, ha="right")
ax.set_ylim(0, 1.15)
ax.set_ylabel("Score (0 à 1)")
ax.set_title("Comparaison des modèles : entraînement et validation")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, frameon=True)   # sous la figure
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/comparaison_modeles.png", dpi=150, facecolor="white")
plt.close(fig)

# figure b : temps d'entraînement
fig, ax = plt.subplots(figsize=(9, 4.5))
barres = ax.barh(ordre, [temps[n] for n in ordre], color="0.6", edgecolor="black", linewidth=0.6)
ax.bar_label(barres, fmt="%.2f s", fontsize=8, padding=3)
ax.invert_yaxis()
ax.set_xlabel("Temps d'entraînement (secondes)")
ax.set_title("Temps d'entraînement par modèle")
ax.set_xlim(0, max(temps.values()) * 1.2)
fig.tight_layout()
if J.complet:
    fig.savefig("8_modelisation/figures/temps_entrainement.png", dpi=150, facecolor="white")
plt.close(fig)
fichiers += ["8_modelisation/figures/comparaison_modeles.png", "8_modelisation/figures/temps_entrainement.png"]

if J.complet:
    print("Fichiers créés :")
    for chemin in fichiers:
        print("  {:<52} {:>8.1f} Ko".format(chemin, os.path.getsize(chemin) / 1024))
else:
    print("Option --bloc : aucun fichier enregistré (seule l'exécution complète enregistre).")
