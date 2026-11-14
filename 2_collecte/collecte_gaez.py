"""
Collecte des indices d'aptitude FAO GAEZ v5 (0 à 10 000, ~1 km, licence CC BY 4.0)
pour les 20 cultures du projet et tous les points de points_parcelles.csv.
Projet ML : choix des cultures en fonction des parcelles - FOFANA / SERME

Choix retenus :
  - climat de référence 2001-2020 (HP0120, données AgERA5)
  - culture pluviale avec gestion intensive (HRLM)
  - culture irriguée (HILM) pour les 3 cultures maraîchères (saison sèche)
  - riz : riz pluvial (RCD) et riz de bas-fond (RCW)
"""
import csv
import os
import time

import numpy as np
import rasterio
from rasterio.windows import from_bounds

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "1_donnees", "brutes")   # données brutes du dépôt
F_POINTS = os.path.join(DOSSIER, "points_parcelles.csv")
F_SORTIE = os.path.join(DOSSIER, "donnees_gaez.csv")
BASE = ("/vsicurl/https://storage.googleapis.com/fao-gismgr-gaez-v5-data/DATA/GAEZ-V5/MAPSET/RES05-SXX30AS/"
        "GAEZ-V5.RES05-SXX30AS.HP0120.AGERA5.HIST.{code}.{gestion}.tif")
CIV = (-8.7, 4.3, -2.4, 10.8)              # rectangle de la Côte d'Ivoire (lon min, lat min, lon max, lat max)

CARTES = {
    "manioc": ("CSV", "HRLM"), "igname": ("YAM", "HRLM"), "banane_plantain": ("BAN", "HRLM"),
    "patate_douce": ("SPO", "HRLM"), "riz_pluvial": ("RCD", "HRLM"), "riz_bas_fond": ("RCW", "HRLM"),
    "mais": ("MZE", "HRLM"), "mil": ("PML", "HRLM"), "sorgho": ("SRG", "HRLM"),
    "tomate": ("TOM", "HRLM"), "oignon": ("ONI", "HRLM"), "gombo": ("OKRA", "HRLM"),
    "arachide": ("GRD", "HRLM"), "soja": ("SOY", "HRLM"), "niebe": ("COW", "HRLM"),
    "cacao": ("COC", "HRLM"), "cafe": ("COF", "HRLM"), "anacarde": ("CSH", "HRLM"),
    "palmier_huile": ("OLP", "HRLM"), "coton": ("COT", "HRLM"), "hevea": ("RUB", "HRLM"),
    "tomate_irriguee": ("TOM", "HILM"), "oignon_irrigue": ("ONI", "HILM"), "gombo_irrigue": ("OKRA", "HILM"),
}
VERIF = {"Bouake centre-ville": (7.690, -5.030), "Bouake campagne": (7.800, -5.200),
         "Soubre": (5.850, -6.550), "Korhogo campagne": (9.350, -5.700), "Abengourou": (6.650, -3.450)}


def lire_carte(code, gestion, essais=5):
    """Lit le rectangle de la Côte d'Ivoire d'une carte GAEZ."""
    url = BASE.format(code=code, gestion=gestion)
    for essai in range(1, essais + 1):
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                              GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="3"):
                with rasterio.open(url) as src:
                    fen = from_bounds(*CIV, transform=src.transform).round_offsets().round_lengths()
                    return src.read(1, window=fen), src.window_transform(fen)
        except Exception as e:
            print(f"   essai {essai}/{essais} échoué ({e.__class__.__name__}), nouvel essai dans {10*essai} s")
            time.sleep(10 * essai)
    return None, None


def valeurs(tableau, transfo, points):
    """Valeur de la carte en chaque point (lat, lon)."""
    inv = ~transfo
    res = []
    for lat, lon in points:
        col, lig = inv * (lon, lat)
        lig, col = int(lig), int(col)
        ok = 0 <= lig < tableau.shape[0] and 0 <= col < tableau.shape[1]
        v = int(tableau[lig, col]) if ok else None
        res.append(None if v is None or v < 0 else v)       # -9 = pas de donnée
    return res


def main():
    with open(F_POINTS, encoding="utf-8") as f:
        points = list(csv.DictReader(f))
    coords = [(float(p["lat"]), float(p["lon"])) for p in points]
    print(f"{len(points)} points.")

    lignes = {p["id"]: {"id": p["id"], "lat": p["lat"], "lon": p["lon"]} for p in points}
    faites = []
    if os.path.exists(F_SORTIE):
        with open(F_SORTIE, encoding="utf-8") as f:
            for l in csv.DictReader(f):
                lignes[l["id"]].update(l)
        faites = [c for c in CARTES if all(lignes[p["id"]].get(c) is not None for p in points)]
        print(f"Reprise : {len(faites)} cartes déjà lues.")

    verif = {}
    for i, (nom, (code, gestion)) in enumerate(CARTES.items(), 1):
        if nom in faites:
            continue
        print(f"[{i}/{len(CARTES)}] {nom} ({code}, {gestion})...")
        tab, transfo = lire_carte(code, gestion)
        if tab is None:
            print("   carte non lue : relancez le script plus tard pour la reprendre.")
            continue
        for p, v in zip(points, valeurs(tab, transfo, coords)):
            lignes[p["id"]][nom] = "" if v is None else v
        vals = np.array([lignes[p["id"]][nom] for p in points if lignes[p["id"]][nom] != ""], dtype=float)
        print(f"   médiane {np.median(vals):.0f} / 10 000 ; part de points à 0 : {np.mean(vals == 0):.0%}")
        if nom in ("manioc", "cacao", "anacarde", "coton"):
            verif[nom] = valeurs(tab, transfo, list(VERIF.values()))
        colonnes = ["id", "lat", "lon"] + [c for c in CARTES if any(c in l for l in lignes.values())]
        with open(F_SORTIE, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=colonnes, extrasaction="ignore"); w.writeheader()
            w.writerows(lignes[p["id"]] for p in points)

    if verif:
        print("\nVérification sur quelques lieux connus (indice sur 10 000) :")
        print("lieu".ljust(22) + "".join(n.ljust(10) for n in verif))
        for k, lieu in enumerate(VERIF):
            print(lieu.ljust(22) + "".join(str(verif[n][k]).ljust(10) for n in verif))
    print(f"\nTerminé -> {F_SORTIE}")


if __name__ == "__main__":
    main()