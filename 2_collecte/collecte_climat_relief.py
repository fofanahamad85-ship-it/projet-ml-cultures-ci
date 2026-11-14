"""
Collecte de la pluviométrie, de la température, de l'altitude et de la pente
pour les parcelles déjà collectées sur iSDAsoil (fichier donnees_sol_isda.csv).
Projet ML : choix des cultures en fonction des parcelles - FOFANA / SERME

Sources (aucun compte nécessaire) :
  - NASA POWER (climatologie, moyennes mensuelles sur plusieurs années) : pluie et température
  - OpenTopoData, modèle de terrain SRTM 30 m : altitude ; la pente est calculée
    à partir de l'altitude de 4 points voisins (nord, sud, est, ouest, à 30 m)

Résultat : donnees_climat_relief.csv (une ligne par parcelle)
Le fichier est complété au fur et à mesure : si la connexion coupe, relancer le script.
"""
import csv
import math
import os
import time

import requests

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "1_donnees", "brutes")   # données brutes du dépôt
F_SOL = os.path.join(DOSSIER, "donnees_sol_isda.csv")
F_SORTIE = os.path.join(DOSSIER, "donnees_climat_relief.csv")

URL_POWER = "https://power.larc.nasa.gov/api/temporal/climatology/point"
URL_TOPO = "https://api.opentopodata.org/v1/srtm30m"
JOURS = {"JAN": 31, "FEB": 28.25, "MAR": 31, "APR": 30, "MAY": 31, "JUN": 30,
         "JUL": 31, "AUG": 31, "SEP": 30, "OCT": 31, "NOV": 30, "DEC": 31}
ECART_M = 30            # distance (m) des points voisins pour le calcul de la pente
COLONNES = ["id", "zone", "lat", "lon", "pluviometrie_annuelle_mm", "temperature_moy_C",
            "altitude_m", "pente_pct"]


def demander(url, params, essais=5):
    """Requête GET avec plusieurs essais si la connexion coupe."""
    for essai in range(1, essais + 1):
        try:
            r = requests.get(url, params=params, timeout=90)
            if r.status_code == 429:                       # trop de requêtes : on patiente
                time.sleep(10 * essai); continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"   essai {essai}/{essais} échoué ({e.__class__.__name__}), nouvel essai dans {5*essai} s")
            time.sleep(5 * essai)
    return None


# ---------- 1. Pluie et température (NASA POWER) ----------
def climat(lat, lon):
    rep = demander(URL_POWER, {"parameters": "PRECTOTCORR,T2M", "community": "AG",
                               "latitude": lat, "longitude": lon, "format": "JSON"})
    if rep is None:
        return None, None
    par = rep["properties"]["parameter"]
    pluie_jour = par["PRECTOTCORR"]                        # mm/jour, pour chaque mois
    pluie_an = sum(pluie_jour[m] * JOURS[m] for m in JOURS)  # mm/an = somme (mm/jour x nb de jours)
    temp = par["T2M"].get("ANN")                           # température moyenne annuelle (°C)
    return round(pluie_an), (round(temp, 1) if temp is not None else None)


# ---------- 2. Altitude et pente (OpenTopoData, SRTM 30 m) ----------
def voisins(lat, lon):
    """Le point et ses 4 voisins à ECART_M mètres : centre, nord, sud, est, ouest."""
    dlat = ECART_M / 111320
    dlon = ECART_M / (111320 * math.cos(math.radians(lat)))
    return [(lat, lon), (lat + dlat, lon), (lat - dlat, lon), (lat, lon + dlon), (lat, lon - dlon)]


def relief(points):
    """points : liste de (lat, lon). Renvoie une liste de (altitude_m, pente_pct)."""
    tous = [v for (la, lo) in points for v in voisins(la, lo)]
    altitudes = []
    for k in range(0, len(tous), 100):                    # 100 positions maximum par requête
        lot = tous[k:k + 100]
        rep = demander(URL_TOPO, {"locations": "|".join(f"{a:.6f},{b:.6f}" for a, b in lot)})
        if rep is None:
            return None
        altitudes += [r.get("elevation") for r in rep["results"]]
        time.sleep(1.1)                                    # limite du service : 1 requête par seconde
    resultats = []
    for i in range(len(points)):
        zc, zn, zs, ze, zo = altitudes[5 * i:5 * i + 5]
        if None in (zc, zn, zs, ze, zo):
            resultats.append((zc, None)); continue
        dz_dx = (ze - zo) / (2 * ECART_M)                  # variation est-ouest
        dz_dy = (zn - zs) / (2 * ECART_M)                  # variation nord-sud
        pente = math.sqrt(dz_dx ** 2 + dz_dy ** 2) * 100   # pente en %
        resultats.append((round(zc), round(pente, 1)))
    return resultats


def main():
    with open(F_SOL, encoding="utf-8") as f:
        parcelles = [{k: l[k] for k in ("id", "zone", "lat", "lon")} for l in csv.DictReader(f)]
    print(f"{len(parcelles)} parcelles à compléter.")

    lignes = {}
    if os.path.exists(F_SORTIE):
        with open(F_SORTIE, encoding="utf-8") as f:
            lignes = {l["id"]: l for l in csv.DictReader(f)}
        print(f"Reprise : {len(lignes)} parcelles déjà traitées.")

    def enregistrer():
        with open(F_SORTIE, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLONNES); w.writeheader()
            w.writerows(lignes[p["id"]] for p in parcelles if p["id"] in lignes)

    # Étape 1 : climat, parcelle par parcelle
    for i, p in enumerate(parcelles, 1):
        if p["id"] in lignes and lignes[p["id"]].get("pluviometrie_annuelle_mm"):
            continue
        pluie, temp = climat(float(p["lat"]), float(p["lon"]))
        if pluie is None:
            print(f"[{i}/{len(parcelles)}] {p['id']} : climat non récupéré (relancer plus tard)")
            continue
        lignes[p["id"]] = {**p, "pluviometrie_annuelle_mm": pluie, "temperature_moy_C": temp,
                           "altitude_m": "", "pente_pct": ""}
        print(f"[{i}/{len(parcelles)}] {p['id']} {p['zone']} : pluie {pluie} mm/an, {temp} °C")
        enregistrer()
        time.sleep(0.5)

    # Étape 2 : altitude et pente, par lots de 20 parcelles (20 x 5 positions = 100)
    a_faire = [p for p in parcelles if p["id"] in lignes and not lignes[p["id"]].get("altitude_m")]
    for k in range(0, len(a_faire), 20):
        lot = a_faire[k:k + 20]
        res = relief([(float(p["lat"]), float(p["lon"])) for p in lot])
        if res is None:
            print("Relief non récupéré pour ce lot (relancer plus tard).")
            continue
        for p, (alt, pente) in zip(lot, res):
            lignes[p["id"]]["altitude_m"] = alt
            lignes[p["id"]]["pente_pct"] = pente
        print(f"Relief : {min(k + 20, len(a_faire))}/{len(a_faire)} parcelles")
        enregistrer()

    complet = sum(1 for l in lignes.values() if l.get("pluviometrie_annuelle_mm") and l.get("altitude_m") not in ("", None))
    print(f"Terminé : {complet}/{len(parcelles)} parcelles complètes dans {F_SORTIE}")


if __name__ == "__main__":
    main()
