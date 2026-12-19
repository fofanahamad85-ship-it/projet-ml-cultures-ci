"""Apprentissage continu (structure prête, source de données à brancher plus tard).

Entrées attendues (CSV, une ligne par envoi, colonnes envoyées par l'application) :
  9_application/collecte/saisies.csv : type, date, lat, lon, saison, <10 variables>, recommandation, fiabilite, zone
  9_application/collecte/retours.csv : type, date, lat, lon, saison, annee, <10 variables>, culture, rendement
Les 10 variables : ph, matiere_organique, azote_N, phosphore_P, potassium_K, retention_eau_CRE,
pluviometrie_annuelle, altitude, pente, temperature_moy (vides si non renseignées).
"""
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "8_modelisation"))
from journal_sortie import Journal
J = Journal(__file__, dossier="9_application/sorties")   # journal de sortie et option --bloc N
import json
import subprocess
import warnings
warnings.filterwarnings("ignore")                    # avertissements non bloquants masqués pour une sortie lisible

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, top_k_accuracy_score

pd.set_option("display.width", 200)
NUM = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
       "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
ENTREES = NUM + ["saison_petite_pluie"]
COLLECTE = "9_application/collecte/"
MIN_RETOURS = 30                                     # retours « bon » nécessaires avant de réentraîner


def lire(nom):
    chemin = COLLECTE + nom
    return pd.read_csv(chemin) if os.path.exists(chemin) else pd.DataFrame()


# ------------------------------------------------------------ BLOC 1 : données collectées
J.bloc(1)
print("\n1. DONNÉES COLLECTÉES")
saisies, retours = lire("saisies.csv"), lire("retours.csv")
print("Saisies :", len(saisies), "| retours de récolte :", len(retours))
if saisies.empty and retours.empty:
    print("Aucune donnée collectée pour le moment (dossier", COLLECTE + ") : rien à faire.")
    print("Le programme s'arrête proprement. Il sera utile quand la collecte sera branchée (js/config.js).")
    sys.exit(0)
collecte = pd.concat([saisies, retours], ignore_index=True)
for v in NUM:                                        # colonnes absentes = valeurs manquantes
    if v not in collecte:
        collecte[v] = np.nan

# ------------------------------------------------------------ BLOC 2 : rapport de dérive
J.bloc(2)
print("\n2. RAPPORT DE DÉRIVE (LES NOUVELLES DONNÉES RESSEMBLENT-ELLES AUX DONNÉES D'APPRENTISSAGE ?)")
with open("docs/data/limites.json", encoding="utf-8") as f:
    limites = json.load(f)
with open("docs/data/reference.json", encoding="utf-8") as f:
    ref = pd.DataFrame(json.load(f)["lignes"], columns=ENTREES)
derive = pd.DataFrame({
    "valeurs_recues": collecte[NUM].notna().sum(),
    "hors_domaine_pct": [100 * ((collecte[v] < limites[v]["min"]) | (collecte[v] > limites[v]["max"])).sum()
                         / max(collecte[v].notna().sum(), 1) for v in NUM],
    "moyenne_apprentissage": ref[NUM].mean(), "moyenne_collecte": collecte[NUM].mean()}, index=NUM)
derive["ecart_en_ecarts_types"] = (derive["moyenne_collecte"] - derive["moyenne_apprentissage"]) / ref[NUM].std()
print(derive.round(2))
print("Un écart supérieur à 0,5 écart-type ou plus de 10 % de valeurs hors domaine mérite d'être examiné.")

# ------------------------------------------------------------ BLOC 3 : K-means recalculé
J.bloc(3)
print("\n3. K-MEANS RECALCULÉ AVEC LES NOUVELLES PARCELLES")
with open("docs/data/grille.json", encoding="utf-8") as f:
    g = json.load(f)
grille = pd.DataFrame(g["lignes"], columns=g["colonnes"])
nouvelles = collecte.dropna(subset=NUM)
sc_km = joblib.load("8_modelisation/modeles/scaler_kmeans.joblib")
tout = pd.concat([grille[NUM], nouvelles[NUM]], ignore_index=True)
km = KMeans(n_clusters=4, n_init=20, random_state=42).fit(sc_km.transform(tout))
print("Parcelles de la grille :", len(grille), "| nouvelles parcelles complètes :", len(nouvelles))
print("Effectifs des groupes avant :", grille["groupe"].value_counts().sort_index().tolist(),
      "| après :", np.bincount(km.labels_).tolist())
print("Le K-means du site n'est pas remplacé automatiquement : les nouveaux groupes sont à examiner d'abord.")

# ------------------------------------------------------------ BLOC 4 : réentraînement
J.bloc(4)
print("\n4. RÉENTRAÎNEMENT AVEC LES RETOURS DE RÉCOLTE")
bons = retours[(retours.get("rendement") == "bon")] if not retours.empty else retours
bons = bons.dropna(subset=NUM) if not bons.empty else bons
with open("docs/data/cultures.json", encoding="utf-8") as f:
    cultures = json.load(f)["codes"]
if not bons.empty:
    bons = bons[bons["culture"].isin(cultures)]
print("Retours « bon », complets, pour une des 20 cultures :", len(bons), "(minimum :", MIN_RETOURS, ")")
if len(bons) < MIN_RETOURS:
    print("Pas encore assez de retours : le modèle n'est pas réentraîné.")
    sys.exit(0)
scaler = joblib.load("8_modelisation/donnees/scaler.joblib")
supp = pd.DataFrame(scaler.transform(bons[NUM]), columns=NUM)
supp["saison_petite_pluie"] = (bons["saison"].to_numpy() == "petite_pluie").astype(int)
supp["culture_cible"] = bons["culture"].to_numpy()
supp["id"] = ["R%04d" % i for i in range(len(supp))]   # identifiants anonymes des retours
jeux = {j: pd.read_excel("8_modelisation/donnees/" + j + ".xlsx") for j in ["entrainement", "validation", "test"]}
with open("8_modelisation/resultats/modele_retenu.json", encoding="utf-8") as f:
    reglages = json.load(f)["reglages"]


def evaluer(apprentissage):
    m = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1, **reglages)
    m.fit(apprentissage[ENTREES], apprentissage["culture_cible"])
    t = jeux["test"]
    return (f1_score(t["culture_cible"], m.predict(t[ENTREES]), average="macro"),
            top_k_accuracy_score(t["culture_cible"], m.predict_proba(t[ENTREES]), k=3, labels=m.classes_))


base = pd.concat([jeux["entrainement"], jeux["validation"]], ignore_index=True)
f1_avant, top3_avant = evaluer(base)
f1_apres, top3_apres = evaluer(pd.concat([base, supp], ignore_index=True))
print("Sur le jeu de test : F1 macro {:.3f} -> {:.3f} | top 3 {:.3f} -> {:.3f}".format(
    f1_avant, f1_apres, top3_avant, top3_apres))
if f1_apres >= f1_avant and top3_apres >= top3_avant:
    if J.complet:
        os.makedirs("9_application/donnees", exist_ok=True)
        supp.to_excel("9_application/donnees/exemples_supplementaires.xlsx", index=False)
        print("Le nouveau modèle ne fait pas moins bien : nouveaux exemples enregistrés, export relancé.")
        subprocess.run([sys.executable, "9_application/export_modele.py"], check=True)
else:
    print("Le nouveau modèle ferait moins bien sur le test : il n'est pas retenu.")
