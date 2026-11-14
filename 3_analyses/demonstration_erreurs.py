import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # on travaille depuis la racine du dépôt
import numpy as np
import pandas as pd

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
df = pd.read_excel("1_donnees/finales/jeu_de_donnees_final.xlsx", sheet_name="donnees")
parc = df.drop_duplicates(subset="id").reset_index(drop=True)
V = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K",
     "retention_eau_CRE", "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"]

# ------------------------------------------------------------ BLOC 1 : création d'erreurs au hasard
print("\n1. CRÉATION D'ERREURS SIMULÉES (sur une copie)")
test = parc[["id"] + V].copy()            # COPIE : les vraies données ne sont jamais modifiées
rng = np.random.default_rng(42)           # générateur aléatoire ; 42 = même tirage à chaque exécution
lignes = rng.choice(len(test), size=8, replace=False)   # 8 parcelles tirées au hasard
erreurs = [("ph", 14.8, "pH impossible (> 14)"),
           ("pluviometrie_annuelle", -350, "pluie négative"),
           ("altitude", 9999, "altitude impossible en Côte d'Ivoire"),
           ("pente", 480, "pente impossible (> 100 %)"),
           ("phosphore_P", 64.0, "erreur de saisie (valeur multipliée par 10)"),
           ("temperature_moy", 263.0, "virgule oubliée (valeur multipliée par 10)"),
           ("azote_N", np.nan, "valeur manquante"),
           ("retention_eau_CRE", np.nan, "valeur manquante")]
for ligne, (var, valeur, motif) in zip(lignes, erreurs):
    vraie = test.loc[ligne, var]
    test.loc[ligne, var] = valeur
    print(f"  parcelle {test.loc[ligne, 'id']} | {var:22s} | vraie valeur {vraie:>7} -> {valeur} ({motif})")

# ------------------------------------------------------------ BLOC 2 : effet des erreurs sur les statistiques
print("\n2. EFFET DES ERREURS SUR LA MOYENNE ET LA MÉDIANE")
comp = pd.DataFrame({"moyenne_vraie": parc[V].mean(),
                     "moyenne_avec_erreurs": test[V].mean(),
                     "mediane_vraie": parc[V].median(),
                     "mediane_avec_erreurs": test[V].median()})
print(comp.round(2))

# ------------------------------------------------------------ BLOC 3 : détection des erreurs
print("\n3. DÉTECTION")

# a) les cases vides
print("a) Valeurs manquantes :")
manquantes = test[V].isna().sum()                 # nombre de cases vides par variable
print(manquantes[manquantes > 0])                 # on n'affiche que les variables concernées

# b) les valeurs impossibles : hors des limites physiques réalistes
LIMITES = {"ph": (0, 14), "matiere_organique": (0, 100), "azote_N": (0, 50), "phosphore_P": (0, 500),
           "potassium_K": (0, 10), "retention_eau_CRE": (0, 100), "pluviometrie_annuelle": (0, 5000),
           "altitude": (0, 1752), "pente": (0, 100), "temperature_moy": (10, 40)}
print("b) Valeurs physiquement impossibles (hors limites réalistes) :")
impossible = pd.DataFrame(False, index=test.index, columns=V)   # tableau Vrai/Faux, Faux au départ
for v, (mn, mx) in LIMITES.items():
    impossible[v] = (test[v] < mn) | (test[v] > mx)             # Vrai si la valeur sort des limites
    for i in test.index[impossible[v]]:
        print(f"  {test.loc[i, 'id']} {v:22s} = {test.loc[i, v]} (limites {mn} à {mx})")

# c) les valeurs possibles mais invraisemblables : très au-delà de ce qui est observé
print("c) Valeurs possibles mais très improbables (au-delà de Q3 + 3 x IQR des vraies données) :")
extreme = pd.DataFrame(False, index=test.index, columns=V)
for v in V:
    q1, q3 = parc[v].quantile(0.25), parc[v].quantile(0.75)
    extreme[v] = (test[v] > q3 + 3 * (q3 - q1)) & ~impossible[v] & (test[v] > parc[v].max())
    for i in test.index[extreme[v]]:
        print(f"  {test.loc[i, 'id']} {v:22s} = {test.loc[i, v]} (maximum réel observé : {parc[v].max()})")

# ------------------------------------------------------------ BLOC 4 : correction des erreurs
print("\n4. TRAITEMENT")
a_corriger = impossible | extreme                 # Vrai pour toute valeur impossible OU invraisemblable
test[V] = test[V].mask(a_corriger)                # étape 1 : chaque valeur fausse devient une case vide (NaN)
print("Cases vides après marquage des erreurs :", int(test[V].isna().sum().sum()))
medianes = test[V].median()                       # étape 2 : médiane de chaque variable, SANS les valeurs fausses
test[V] = test[V].fillna(medianes)                # étape 3 : chaque case vide reçoit la médiane de sa variable
print("Cases vides après imputation par la médiane :", int(test[V].isna().sum().sum()))

# ------------------------------------------------------------ BLOC 5 : vérification du résultat
print("\n5. VÉRIFICATION : STATISTIQUES APRÈS TRAITEMENT")
verif = pd.DataFrame({"moyenne_vraie": parc[V].mean(),                  # moyenne des vraies données
                      "moyenne_apres_traitement": test[V].mean(),       # moyenne après correction
                      "ecart_%": 100 * (test[V].mean() - parc[V].mean()) / parc[V].mean()})  # écart en %
print(verif.round(3))