"""
Étape de reconnaissance FAO GAEZ v5 (aptitude des cultures, ~1 km, licence CC BY 4.0)
Projet ML : choix des cultures en fonction des parcelles - FOFANA / SERME

1. liste les cartes de l'indice d'aptitude (RES05-SXX30AS) dans le stockage public de la FAO
   -> gaez_fichiers.csv (nom, culture, période, gestion, taille)
2. lit la valeur d'aptitude du manioc à Bouaké, sans télécharger la carte entière
"""
import csv
import os

import requests

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "1_donnees", "brutes")   # données brutes du dépôt
SEAU = "fao-gismgr-gaez-v5-data"
PREFIXE = "DATA/GAEZ-V5/MAPSET/RES05-SXX30AS/"
API = f"https://storage.googleapis.com/storage/v1/b/{SEAU}/o"


def lister():
    fichiers, jeton = [], None
    while True:
        params = {"prefix": PREFIXE, "fields": "items(name,size),nextPageToken", "maxResults": 1000}
        if jeton:
            params["pageToken"] = jeton
        r = requests.get(API, params=params, timeout=120)
        r.raise_for_status()
        d = r.json()
        fichiers += d.get("items", [])
        jeton = d.get("nextPageToken")
        print(f"   {len(fichiers)} fichiers listés...")
        if not jeton:
            return fichiers


def main():
    print("1. Liste des cartes GAEZ v5 (indice d'aptitude)...")
    fichiers = lister()
    lignes = []
    for f in fichiers:
        if not f["name"].endswith(".tif"):                 # on ne garde que les cartes (.tif)
            continue
        nom = os.path.basename(f["name"])
        morceaux = nom.replace(".tif", "").split(".")      # GAEZ-V5.VARIABLE.PERIODE.MODELE.SCENARIO.CULTURE.GESTION
        lignes.append({"fichier": nom, "chemin": f["name"], "taille_Mo": round(int(f["size"]) / 1e6, 1),
                       "periode": morceaux[2] if len(morceaux) > 2 else "",
                       "scenario": morceaux[4] if len(morceaux) > 4 else "",
                       "culture": morceaux[5] if len(morceaux) > 5 else "",
                       "gestion": morceaux[6] if len(morceaux) > 6 else ""})
    with open(os.path.join(DOSSIER, "gaez_fichiers.csv"), "w", newline="", encoding="utf-8") as fo:
        w = csv.DictWriter(fo, fieldnames=list(lignes[0])); w.writeheader(); w.writerows(lignes)
    print(f"   -> gaez_fichiers.csv ({len(lignes)} cartes)")

    hist = [l for l in lignes if l["scenario"] == "HIST"]
    print("   Périodes historiques :", sorted({l["periode"] for l in hist}))
    print("   Gestions :", sorted({l["gestion"] for l in hist}))
    print("   Cultures :", " ".join(sorted({l["culture"] for l in hist})))

    print("2. Test de lecture à distance (manioc, Bouaké)...")
    try:
        import rasterio
    except ImportError:
        print("   rasterio n'est pas installé : python -m pip install rasterio --timeout 120 --retries 10")
        return
    # carte du manioc, climat 2001-2020, culture pluviale, gestion intensive (HRLM)
    test = next((l for l in hist if l["culture"] == "CSV" and l["periode"] == "HP0120" and l["gestion"] == "HRLM"),
                None)
    if test is None:
        print("   Carte du manioc (HP0120, HRLM) introuvable dans la liste.")
        return
    url = f"/vsicurl/https://storage.googleapis.com/{SEAU}/{test['chemin']}"
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        with rasterio.open(url) as src:
            print(f"   Fichier : {test['fichier']} ({test['taille_Mo']} Mo)")
            print(f"   Tuilé : {src.profile.get('tiled')}, blocs {src.block_shapes[0]}, aperçus : {src.overviews(1)}")
            valeur = next(src.sample([(-5.03, 7.69)]))[0]
            print(f"   Indice d'aptitude du manioc à Bouaké : {valeur} (sur 10 000)")


if __name__ == "__main__":
    main()