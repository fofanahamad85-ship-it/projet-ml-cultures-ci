import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "8_modelisation"))
from journal_sortie import Journal
J = Journal(__file__, dossier="9_application/sorties")   # journal de sortie et option --bloc N
import json
import time
import urllib.parse
import urllib.request
import warnings
warnings.filterwarnings("ignore")                    # avertissements non bloquants masqués pour une sortie lisible

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, top_k_accuracy_score

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)

NUM = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
       "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]
ENTREES = NUM + ["saison_petite_pluie"]
CIBLE = "culture_cible"
SORTIE = "docs/data/"
K_VOISINS = 10
SUPPLEMENTAIRES = "9_application/donnees/exemples_supplementaires.xlsx"   # écrit par apprentissage_continu.py
os.makedirs(SORTIE, exist_ok=True)
tailles = {}


def ecrire(nom, contenu):
    """Écrit un fichier JSON compact dans docs/data/ (seulement en exécution complète)."""
    if J.complet:
        with open(SORTIE + nom, "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False, separators=(",", ":"))
        tailles[nom] = os.path.getsize(SORTIE + nom)


def top3(proba, classes):
    return [list(classes[np.argsort(-p, kind="stable")[:3]]) for p in proba]


# ------------------------------------------------------------ BLOC 1 : données et modèle final
J.bloc(1)
print("\n1. DONNÉES ET MODÈLE FINAL")
brut = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
brut = brut[brut["saison"] != "saison_seche"].reset_index(drop=True)
brut["saison_petite_pluie"] = (brut["saison"] == "petite_pluie").astype(int)
jeux = {j: pd.read_excel("8_modelisation/donnees/" + j + ".xlsx") for j in ["entrainement", "validation", "test"]}
apprentissage = pd.concat([jeux["entrainement"], jeux["validation"]], ignore_index=True)   # déjà standardisé
if os.path.exists(SUPPLEMENTAIRES):                  # nouveaux exemples issus des retours de récolte
    supp = pd.read_excel(SUPPLEMENTAIRES)
    apprentissage = pd.concat([apprentissage, supp], ignore_index=True)
    print("Exemples supplémentaires (retours de récolte) ajoutés :", len(supp))
with open("8_modelisation/resultats/modele_retenu.json", encoding="utf-8") as f:
    retenu = json.load(f)
modele = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1,
                                **retenu["reglages"])
modele.fit(apprentissage[ENTREES], apprentissage[CIBLE])
classes = modele.classes_
scaler = joblib.load("8_modelisation/donnees/scaler.joblib")
print("Modèle :", retenu["modele"], retenu["reglages"], "| 300 arbres | lignes d'apprentissage :", len(apprentissage))
# valeurs BRUTES des lignes d'apprentissage (pour l'imputation dans le navigateur)
cles = ["id", "saison_petite_pluie"]
reference = apprentissage[cles].merge(brut[cles + NUM], on=cles, how="left")
print("Lignes de référence (valeurs brutes) :", len(reference), "| valeurs manquantes :",
      int(reference[NUM].isna().sum().sum()))

# ------------------------------------------------------------ BLOC 2 : export de la forêt
J.bloc(2)
print("\n2. EXPORT DE LA FORÊT ALÉATOIRE (modele.json)")
arbres = []
for est in modele.estimators_:
    t = est.tree_
    feuilles = {}
    for n in np.where(t.children_left == -1)[0]:
        p = t.value[n, 0] / t.value[n, 0].sum()      # probabilités normalisées de la feuille
        feuilles[int(n)] = [x for c in np.nonzero(p)[0] for x in (int(c), round(float(p[c]), 4))]
    arbres.append({"feature": t.feature.tolist(), "threshold": t.threshold.tolist(),   # seuils non arrondis
                   "left": t.children_left.tolist(), "right": t.children_right.tolist(),
                   "feuilles": feuilles})
print("Arbres :", len(arbres), "| noeuds au total :", sum(len(a["feature"]) for a in arbres))
print("Feuilles : seules les probabilités non nulles sont écrites (paires classe, probabilité),")
print("pour alléger le fichier (une connexion lente doit pouvoir le charger).")
ecrire("modele.json", {"variables": ENTREES, "classes": list(classes), "arbres": arbres})


def predire_json(X_std):
    """Parcours des arbres exportés, comme le fera le JavaScript (comparaisons en float32, comme scikit-learn)."""
    X32 = np.asarray(X_std, dtype=np.float32)
    total = np.zeros((len(X32), len(classes)))
    for a in arbres:
        f, s, g, d = (np.array(a[k]) for k in ("feature", "threshold", "left", "right"))
        noeud = np.zeros(len(X32), dtype=int)
        actifs = g[noeud] != -1
        while actifs.any():
            n = noeud[actifs]
            aller_gauche = X32[actifs, f[n]] <= s[n]
            noeud[actifs] = np.where(aller_gauche, g[n], d[n])
            actifs = g[noeud] != -1
        for i, n in enumerate(noeud):
            v = a["feuilles"][int(n)]
            total[i, v[0::2]] += v[1::2]
    return total / len(arbres)


X_tout = brut[NUM].copy()
X_tout_std = np.column_stack([scaler.transform(X_tout), brut["saison_petite_pluie"]])
p_sk = modele.predict_proba(X_tout_std)
p_js = predire_json(X_tout_std)
ecart = np.abs(p_sk - p_js).max()
t_sk, t_js = top3(p_sk, classes), top3(p_js, classes)
memes = sum(a == b for a, b in zip(t_sk, t_js))
memes_ens = sum(set(a) == set(b) for a, b in zip(t_sk, t_js))
print("Vérification sur les", len(brut), "lignes : écart maximal des probabilités = {:.6f} (< 0,001 : {})".format(
    ecart, "oui" if ecart < 0.001 else "NON"))
print("Même top 3 (même ordre) :", memes, "/", len(brut), "| mêmes 3 cultures :", memes_ens, "/", len(brut))

# ------------------------------------------------------------ BLOC 3 : standardisation, K-means, grille
J.bloc(3)
print("\n3. STANDARDISATION, K-MEANS ET GRILLE DES PARCELLES")
ecrire("scaler.json", {"variables": NUM, "moyenne": scaler.mean_.tolist(), "ecart_type": scaler.scale_.tolist()})
km = joblib.load("8_modelisation/modeles/kmeans.joblib")
sc_km = joblib.load("8_modelisation/modeles/scaler_kmeans.joblib")
with open("8_modelisation/resultats/groupes.json", encoding="utf-8") as f:
    groupes = json.load(f)
ecrire("kmeans.json", {"variables": NUM, "centres": km.cluster_centers_.tolist(),
                       "moyenne": sc_km.mean_.tolist(), "ecart_type": sc_km.scale_.tolist(),
                       "noms": groupes["groupes"], "seuil_atypique": groupes["seuil_atypique"]})
print("K-means :", len(km.cluster_centers_), "groupes | seuil d'atypicité :", round(groupes["seuil_atypique"], 3))
parc = brut[brut["saison"] == "grande_pluie"].reset_index(drop=True)
parc["groupe"] = km.predict(sc_km.transform(parc[NUM]))
ecrire("grille.json", {"colonnes": ["id", "lat", "lon"] + NUM + ["groupe"],
                       "lignes": parc[["id", "lat", "lon"] + NUM + ["groupe"]].values.tolist()})
print("Grille :", len(parc), "parcelles | effectif par groupe :", parc["groupe"].value_counts().sort_index().tolist())
ecrire("reference.json", {"colonnes": ENTREES, "lignes": np.column_stack(
    [reference[NUM], apprentissage["saison_petite_pluie"]]).tolist()})
print("Référence pour l'imputation :", len(reference), "lignes (valeurs brutes)")

# ------------------------------------------------------------ BLOC 4 : limites, cultures, importance
J.bloc(4)
print("\n4. LIMITES DES VARIABLES, CULTURES ET IMPORTANCE")
UNITES = {"ph": "", "matiere_organique": "%", "azote_N": "g/kg", "phosphore_P": "mg/kg", "potassium_K": "cmol/kg",
          "retention_eau_CRE": "%", "pluviometrie_annuelle": "mm/an", "altitude": "m", "pente": "%",
          "temperature_moy": "°C"}
PHYSIQUE = {"ph": [0, 14], "matiere_organique": [0, 100], "retention_eau_CRE": [0, 100], "azote_N": [0, None],
            "phosphore_P": [0, None], "potassium_K": [0, None], "pente": [0, None], "temperature_moy": [0, 50],
            "altitude": [-50, 3000], "pluviometrie_annuelle": [0, 6000]}
limites = {}
for v in NUM:
    q1, q3 = reference[v].quantile(0.25), reference[v].quantile(0.75)
    limites[v] = {"unite": UNITES[v], "physique": PHYSIQUE[v],
                  "min": float(reference[v].min()), "max": float(reference[v].max()),
                  "q1": float(q1), "q3": float(q3), "iqr": float(q3 - q1),
                  "bas_3iqr": float(q1 - 3 * (q3 - q1)), "haut_3iqr": float(q3 + 3 * (q3 - q1))}
# seuils au-delà desquels l'unité est probablement erronée
limites["potassium_K"]["unite_douteuse"] = {"seuil": 5, "unite": "ppm (mg/kg)", "diviseur": 391}
limites["matiere_organique"]["unite_douteuse"] = {"seuil": 20, "unite": "g/kg de carbone organique",
                                                  "multiplicateur": 0.1724}
tab = pd.DataFrame(limites).T[["unite", "physique", "min", "max", "q1", "q3", "bas_3iqr", "haut_3iqr"]]
print(tab.to_string(float_format=lambda x: "%.3f" % x))
ecrire("limites.json", limites)

NOMS = {"anacarde": "Anacarde", "arachide": "Arachide", "banane_plantain": "Banane plantain", "cacao": "Cacao",
        "cafe": "Café", "coton": "Coton", "gombo": "Gombo", "hevea": "Hévéa", "igname": "Igname", "mais": "Maïs",
        "manioc": "Manioc", "mil": "Mil", "niebe": "Niébé", "oignon": "Oignon", "palmier_huile": "Palmier à huile",
        "patate_douce": "Patate douce", "riz": "Riz", "soja": "Soja", "sorgho": "Sorgho", "tomate": "Tomate"}
petite = sorted(apprentissage.loc[apprentissage["saison_petite_pluie"] == 1, CIBLE].unique())
ecrire("cultures.json", {"codes": list(classes), "noms": NOMS, "petite_saison": petite})
print("\nCultures :", len(classes), "| possibles en petite saison :", len(petite), "->",
      ", ".join(NOMS[c] for c in petite))
imp = pd.read_excel("8_modelisation/resultats/evaluation_finale.xlsx", sheet_name="importance", index_col=0)
ecrire("importance.json", {v: float(imp.loc[v, "permutation"]) for v in imp.index})
print("Importance par permutation :", ", ".join("{} {:.3f}".format(v, imp.loc[v, "permutation"]) for v in imp.index))

# ------------------------------------------------------------ BLOC 5 : performances et données partielles
J.bloc(5)
print("\n5. PERFORMANCES ET DONNÉES PARTIELLES (JEU DE TEST, MESURE UNIQUEMENT)")
scores = pd.read_excel("8_modelisation/resultats/evaluation_finale.xlsx", sheet_name="scores", index_col=0)
test = jeux["test"].merge(brut[cles + NUM], on=cles, how="left", suffixes=("_std", ""))
ref_std = np.column_stack([scaler.transform(reference[NUM]), apprentissage["saison_petite_pluie"]])
test_std = np.column_stack([scaler.transform(test[NUM]), test["saison_petite_pluie"]])


def predire_partiel(X_std, connues):
    """Imputation par les K plus proches voisins (variables connues standardisées), puis moyenne des
    probabilités des K versions complétées : la même méthode que dans le navigateur (imputation.js)."""
    idx = [ENTREES.index(v) for v in connues]
    manquantes = [i for i in range(len(ENTREES)) if i not in idx]
    if not manquantes:
        return modele.predict_proba(X_std)
    proba = np.zeros((len(X_std), len(classes)))
    for i, x in enumerate(X_std):
        dist = np.sqrt(((ref_std[:, idx] - x[idx]) ** 2).sum(axis=1))
        voisins = np.argsort(dist, kind="stable")[:K_VOISINS]
        versions = np.repeat(x[None, :], K_VOISINS, axis=0)
        versions[:, manquantes] = ref_std[voisins][:, manquantes]
        proba[i] = modele.predict_proba(versions).mean(axis=0)
    return proba


CLIMAT_RELIEF = ["pluviometrie_annuelle", "temperature_moy", "altitude", "pente"]
SOL = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE"]
CAS = [("11 variables", ENTREES),
       ("8 variables (sans phosphore, potassium, matière organique)",
        [v for v in ENTREES if v not in ("phosphore_P", "potassium_K", "matiere_organique")]),
       ("climat + relief + saison", CLIMAT_RELIEF + ["saison_petite_pluie"]),
       ("pH + pluie + saison", ["ph", "pluviometrie_annuelle", "saison_petite_pluie"]),
       ("sol seul + saison", SOL + ["saison_petite_pluie"]),
       ("saison seule", ["saison_petite_pluie"])]
partiel = []
for nom, connues in CAS:
    p = predire_partiel(test_std, connues)
    pred = classes[p.argmax(axis=1)]
    partiel.append({"cas": nom, "variables": connues, "exactitude": accuracy_score(test[CIBLE], pred),
                    "f1_macro": f1_score(test[CIBLE], pred, average="macro"),
                    "top3": top_k_accuracy_score(test[CIBLE], p, k=3, labels=classes)})
tab_partiel = pd.DataFrame(partiel).set_index("cas").drop(columns="variables")
print("Imputation par les", K_VOISINS, "plus proches voisins parmi les", len(reference), "lignes de référence :")
print(tab_partiel.round(3))
ecrire("performances.json", {
    "test": {k: float(scores.loc[k, scores.columns[0]]) for k in scores.index},
    "validation": {k: float(scores.loc[k, scores.columns[1]]) for k in scores.index},
    "reference": {k: float(scores.loc[k, scores.columns[2]]) for k in scores.index},
    "reference_culture": scores.columns[2].split("(")[-1].rstrip(")"),
    "lignes_test": len(test), "zones_test": int(test["zone_geo"].nunique()),
    "lignes_apprentissage": len(apprentissage), "k_voisins": K_VOISINS,
    "donnees_partielles": [{k: (v if k in ("cas", "variables") else float(v)) for k, v in c.items()} for c in partiel]})

# ------------------------------------------------------------ BLOC 6 : localités et fichier de vérification
J.bloc(6)
print("\n6. LOCALITÉS (CHEFS-LIEUX DE RÉGION) ET FICHIER DE VÉRIFICATION")
CHEFS_LIEUX = [("Agboville", "Agnéby-Tiassa"), ("Touba", "Bafing"), ("Boundiali", "Bagoué"), ("Toumodi", "Bélier"),
               ("Mankono", "Béré"), ("Bouna", "Bounkani"), ("Guiglo", "Cavally"), ("Minignan", "Folon"),
               ("Bouaké", "Gbêkê"), ("Sassandra", "Gbôklé"), ("Gagnoa", "Gôh"), ("Bondoukou", "Gontougo"),
               ("Dabou", "Grands-Ponts"), ("Duékoué", "Guémon"), ("Katiola", "Hambol"), ("Daloa", "Haut-Sassandra"),
               ("Daoukro", "Iffou"), ("Abengourou", "Indénié-Djuablin"), ("Odienné", "Kabadougou"),
               ("Adzopé", "La Mé"), ("Divo", "Lôh-Djiboua"), ("Bouaflé", "Marahoué"), ("Bongouanou", "Moronou"),
               ("Soubré", "Nawa"), ("Dimbokro", "N'Zi"), ("Korhogo", "Poro"), ("San-Pédro", "San-Pédro"),
               ("Aboisso", "Sud-Comoé"), ("Ferkessédougou", "Tchologo"), ("Man", "Tonkpi"), ("Séguéla", "Worodougou")]
fichier_loc = SORTIE + "localites.json"
if os.path.exists(fichier_loc):                      # coordonnées déjà obtenues : on ne réinterroge pas Nominatim
    with open(fichier_loc, encoding="utf-8") as f:
        localites = json.load(f)
    print("Localités relues depuis docs/data/localites.json (Nominatim n'est interrogé qu'une seule fois).")
elif J.complet:
    localites, introuvables = [], []
    for ville, region in CHEFS_LIEUX:
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
            {"q": ville, "countrycodes": "ci", "format": "json", "limit": 1})
        requete = urllib.request.Request(url, headers={"User-Agent": "application-cultures-ci/1.0 (projet etudiant)"})
        with urllib.request.urlopen(requete, timeout=120) as r:   # vérification SSL conservée
            rep = json.loads(r.read().decode("utf-8"))
        if rep:
            localites.append({"nom": ville, "region": region, "lat": round(float(rep[0]["lat"]), 5),
                              "lon": round(float(rep[0]["lon"]), 5)})
        else:
            introuvables.append(ville)
        time.sleep(1.1)                              # au plus une requête par seconde (règles de Nominatim)
    print("Localités trouvées :", len(localites), "/", len(CHEFS_LIEUX))
    print("Localités non trouvées :", ", ".join(introuvables) if introuvables else "aucune")
else:
    localites = []
for l in localites:
    print("  {:<16} {:<18} {:>9.5f} {:>9.5f}".format(l["nom"], l["region"], l["lat"], l["lon"]))
ecrire("localites.json", localites)

echant = brut.sample(100, random_state=42)
X_ech = np.column_stack([scaler.transform(echant[NUM]), echant["saison_petite_pluie"]])
p_ech = modele.predict_proba(X_ech)
ecrire("verification.json", {"variables": ENTREES, "classes": list(classes), "lignes": [
    {"id": r.id, "valeurs": [float(r[v]) for v in NUM] + [int(r.saison_petite_pluie)],
     "proba": [round(float(x), 6) for x in p]} for (_, r), p in zip(echant.iterrows(), p_ech)]})
print("Fichier de vérification : 100 lignes tirées au hasard (random_state=42), probabilités de scikit-learn")

# ------------------------------------------------------------ BLOC 7 : fichiers créés
J.bloc(7)
print("\n7. FICHIERS CRÉÉS DANS docs/data/")
if J.complet:
    for nom, taille in tailles.items():
        print("  {:<20} {:>9.1f} Ko".format(nom, taille / 1024))
    print("  {:<20} {:>9.1f} Ko".format("total", sum(tailles.values()) / 1024))
else:
    print("Option --bloc : aucun fichier enregistré (seule l'exécution complète enregistre).")
