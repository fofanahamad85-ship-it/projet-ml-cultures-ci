"""
Assemblage du jeu de données final (étape 1.1)
Projet ML : choix des cultures en fonction des parcelles - FOFANA / SERME

Entrées (dossier collecte_grille) : donnees_sol_isda.csv, donnees_climat_relief.csv, donnees_gaez.csv
Sortie : jeu_de_donnees_final.xlsx
  - feuille « donnees »               : une ligne par parcelle et par saison (variables + culture cible)
  - feuille « autres_proprietes_sol » : propriétés iSDA hors de nos variables (étudiées en 1.4)
  - feuille « indices_gaez »          : indices d'aptitude GAEZ bruts (0 à 10 000)
  - feuille « dictionnaire »          : unité, type, source et conversion de chaque variable
"""
import os

import numpy as np
import pandas as pd

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DOSSIER = os.path.join(RACINE, "1_donnees", "brutes")      # entrées : données brutes
FINALES = os.path.join(RACINE, "1_donnees", "finales")     # sortie : jeu de données final
sol = pd.read_csv(os.path.join(DOSSIER, "donnees_sol_isda.csv"))
cr = pd.read_csv(os.path.join(DOSSIER, "donnees_climat_relief.csv"))
gz = pd.read_csv(os.path.join(DOSSIER, "donnees_gaez.csv"))

# ---------- 1. Fusion des trois sources ----------
d = sol.merge(cr.drop(columns=["zone", "lat", "lon"]), on="id").merge(gz.drop(columns=["lat", "lon"]), on="id")
print("Parcelles après fusion :", len(d))

# ---------- 2. Conversions vers nos unités ----------
mo = d["carbon_organic"] * 1.724 / 10                       # carbone organique (g/kg) -> matière organique (%)
S, C = d["sand_content"] / 100, d["clay_content"] / 100
t = -0.251 * S + 0.195 * C + 0.011 * mo + 0.006 * S * mo - 0.027 * C * mo + 0.452 * S * C + 0.299
cre = (t + (1.283 * t ** 2 - 0.374 * t - 0.015)) * 100      # rétention en eau estimée (Saxton et Rawls, 2006)

parc = pd.DataFrame({
    "id": d["id"], "zone": d["zone"], "lat": d["lat"], "lon": d["lon"],
    "ph": d["ph"], "matiere_organique": mo.round(2), "azote_N": d["nitrogen_total"],
    "phosphore_P": d["phosphorous_extractable"], "potassium_K": (d["potassium_extractable"] / 391).round(3),
    "retention_eau_CRE": cre.round(1), "pluviometrie_annuelle": d["pluviometrie_annuelle_mm"],
    "altitude": d["altitude_m"], "pente": d["pente_pct"], "temperature_moy": d["temperature_moy_C"],
})

# ---------- 3. Culture cible (FAO GAEZ v5, méthode de l'avantage comparatif) ----------
d["riz"] = d[["riz_pluvial", "riz_bas_fond"]].max(axis=1)
C20 = ["manioc", "igname", "banane_plantain", "patate_douce", "riz", "mais", "mil", "sorgho", "tomate",
       "oignon", "gombo", "arachide", "soja", "niebe", "cacao", "cafe", "anacarde", "palmier_huile", "coton", "hevea"]
COURT = ["patate_douce", "riz", "mais", "mil", "sorgho", "tomate", "oignon", "gombo", "arachide", "soja", "niebe"]
IRR = {"tomate": "tomate_irriguee", "oignon": "oignon_irrigue", "gombo": "gombo_irrigue"}

apte = d[C20].fillna(0).max(axis=1) > 0                     # 0 partout = ville ou plan d'eau : pas de culture
print("Parcelles écartées (zone bâtie ou plan d'eau, aucune aptitude GAEZ) :", int((~apte).sum()))
d, parc = d[apte].reset_index(drop=True), parc[apte].reset_index(drop=True)

# rang national de chaque parcelle pour chaque culture (0 si la culture y est inapte)
X = d[C20].fillna(0)
R = X.rank(pct=True) * (X > 0)
Xi = d[list(IRR.values())].fillna(0)
Xi.columns = list(IRR)
Ri = Xi.rank(pct=True) * (Xi > 0)


def top3(rangs, candidats):
    r = rangs[candidats]
    r = r[r > 0].sort_values(ascending=False)
    return list(r.index[:3]) + [None] * (3 - len(r.index[:3]))


lignes = []
for i in range(len(parc)):
    saisons = {"grande_pluie": (R.iloc[i], C20)}
    if parc.loc[i, "lat"] < 8:                              # petite saison des pluies : régime bimodal (sud et centre)
        saisons["petite_pluie"] = (R.iloc[i], COURT)
    saisons["saison_seche"] = (Ri.iloc[i], list(IRR))       # saison sèche : maraîchage irrigué
    for s, (rangs, cands) in saisons.items():
        t3 = top3(rangs, cands)
        if t3[0] is None:
            continue
        lignes.append({**parc.loc[i].to_dict(), "saison": s, "culture_cible": t3[0],
                       "culture_2": t3[1], "culture_3": t3[2]})
final = pd.DataFrame(lignes)
print("Lignes du jeu final :", len(final))
print(final["saison"].value_counts().to_string())
print(final["culture_cible"].value_counts().to_string())

# ---------- 4. Feuilles annexes et enregistrement ----------
autres = d[["id", "aluminium_extractable", "magnesium_extractable", "calcium_extractable", "iron_extractable",
            "zinc_extractable", "sulphur_extractable", "carbon_total", "bulk_density", "stone_content",
            "silt_content", "clay_content", "sand_content", "texture_class", "cation_exchange_capacity"]]
indices = d[["id"] + C20 + ["riz_pluvial", "riz_bas_fond"] + list(IRR.values())]
dico = pd.DataFrame([
    ("ph", "sans unité", "numérique", "entrée", "iSDAsoil (0-20 cm)", "aucune"),
    ("matiere_organique", "%", "numérique", "entrée", "iSDAsoil carbon_organic (g/kg)", "x 1,724 / 10"),
    ("azote_N", "g/kg", "numérique", "entrée", "iSDAsoil nitrogen_total", "aucune"),
    ("phosphore_P", "mg/kg", "numérique", "entrée", "iSDAsoil phosphorous_extractable (ppm)", "aucune (1 ppm = 1 mg/kg)"),
    ("potassium_K", "cmol/kg", "numérique", "entrée", "iSDAsoil potassium_extractable (ppm)", "/ 391"),
    ("retention_eau_CRE", "% vol.", "numérique", "entrée", "iSDAsoil sable, argile + MO", "estimation Saxton et Rawls (2006)"),
    ("pluviometrie_annuelle", "mm/an", "numérique", "entrée", "NASA POWER PRECTOTCORR (moyennes mensuelles)", "somme des 12 mois"),
    ("altitude", "m", "numérique", "entrée", "OpenTopoData SRTM 30 m", "aucune"),
    ("pente", "%", "numérique", "entrée", "OpenTopoData SRTM 30 m", "calculée sur 4 voisins à 30 m"),
    ("saison", "aucune", "texte", "entrée", "choix de l'agriculteur", "grande_pluie, petite_pluie, saison_seche"),
    ("temperature_moy", "°C", "numérique", "candidate (étudiée en 1.4)", "NASA POWER T2M", "moyenne annuelle"),
    ("culture_cible", "aucune", "texte", "sortie", "FAO GAEZ v5 (indice d'aptitude, ~1 km)", "avantage comparatif (rang national)"),
    ("culture_2, culture_3", "aucune", "texte", "information (top 3)", "FAO GAEZ v5", "2e et 3e rangs"),
    ("id, zone, lat, lon", "-", "texte / numérique", "identification (non utilisée par le modèle)", "grille de points", "-"),
], columns=["variable", "unité", "type", "rôle", "source", "conversion / remarque"])

sortie = os.path.join(FINALES, "jeu_de_donnees_final.xlsx")
with pd.ExcelWriter(sortie) as w:
    final.to_excel(w, sheet_name="donnees", index=False)
    autres.to_excel(w, sheet_name="autres_proprietes_sol", index=False)
    indices.to_excel(w, sheet_name="indices_gaez", index=False)
    dico.to_excel(w, sheet_name="dictionnaire", index=False)
print("Fichier enregistré :", sortie)
