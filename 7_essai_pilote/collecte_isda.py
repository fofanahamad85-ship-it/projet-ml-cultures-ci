"""
Collecte des propriétés du sol depuis l'API iSDAsoil (iSDA, licence CC BY 4.0)
Projet ML : choix des cultures en fonction des parcelles - FOFANA / SERME
"""
import csv
import json
import math
import os
import random
import time
from getpass import getpass

import requests

URL = "https://api.isda-africa.com"
PROFONDEUR = "0-20"          # couche cultivée (cm)
POINTS_PAR_ZONE = 10         # 20 zones x 10 points = 200 parcelles
RAYON_KM = 15                # points tirés dans un rayon de 15 km autour de chaque ville
ATTENTE = 1.0                # pause (s) entre deux requêtes

# Zones agricoles de Côte d'Ivoire (latitude, longitude du centre)
ZONES = {
    "Korhogo": (9.458, -5.629), "Ferkessedougou": (9.593, -5.194), "Odienne": (9.510, -7.564),
    "Boundiali": (9.521, -6.487), "Bouake": (7.690, -5.030), "Katiola": (8.137, -5.101),
    "Bondoukou": (8.040, -2.800), "Seguela": (7.961, -6.673), "Touba": (8.284, -7.683),
    "Man": (7.412, -7.554), "Daloa": (6.877, -6.450), "Gagnoa": (6.131, -5.951),
    "Soubre": (5.785, -6.606), "San-Pedro": (4.748, -6.636), "Abengourou": (6.730, -3.496),
    "Yamoussoukro": (6.820, -5.277), "Dimbokro": (6.647, -4.705), "Divo": (5.837, -5.357),
    "Agboville": (5.928, -4.213), "Aboisso": (5.467, -3.207),
}

DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_POINTS = os.path.join(DOSSIER, "points_parcelles.csv")
F_SOL = os.path.join(DOSSIER, "donnees_sol_isda.csv")
F_BRUT = os.path.join(DOSSIER, "reponses_brutes")


# ---------- 1. Connexion ----------
class Session:
    def __init__(self):
        self.utilisateur = input("Nom d'utilisateur (email) iSDA : ").strip()
        self.mot_de_passe = getpass("Mot de passe iSDA (rien ne s'affiche, c'est normal) : ")
        self.jeton, self.heure = None, 0
        self.connecter()

    def connecter(self):
        r = requests.post(f"{URL}/login",
                          data={"grant_type": "password", "username": self.utilisateur, "password": self.mot_de_passe},
                          headers={"accept": "application/json"}, timeout=60)
        if r.status_code == 401:
            raise SystemExit("Identifiants refusés : vérifiez le nom d'utilisateur et le mot de passe iSDA.")
        r.raise_for_status()
        self.jeton, self.heure = r.json()["access_token"], time.time()
        print("Connexion réussie.")

    def get(self, chemin, params=None):
        if time.time() - self.heure > 50 * 60:           # le jeton expire après 60 min
            self.connecter()
        for essai in range(1, 6):                          # 5 essais si la connexion coupe
            try:
                r = requests.get(f"{URL}{chemin}", params=params, timeout=90,
                                 headers={"Authorization": f"Bearer {self.jeton}", "accept": "application/json"})
                if r.status_code == 401:
                    self.connecter(); continue
                r.raise_for_status()
                return r.json()
            except requests.RequestException as e:
                print(f"   essai {essai}/5 échoué ({e.__class__.__name__}), nouvel essai dans {5*essai} s")
                time.sleep(5 * essai)
        return None


# ---------- 2. Génération des points (parcelles) ----------
def generer_points():
    if os.path.exists(F_POINTS):
        with open(F_POINTS, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    random.seed(42)                                        # mêmes points à chaque exécution
    points, n = [], 1
    for zone, (lat0, lon0) in ZONES.items():
        for _ in range(POINTS_PAR_ZONE):
            d = RAYON_KM / 111 * random.random() ** 0.5    # 1 degré ~ 111 km
            a = random.uniform(0, 6.2832)
            lat = lat0 + d * math.cos(a)
            lon = lon0 + d * math.sin(a) / math.cos(math.radians(lat0))
            points.append({"id": f"P{n:04d}", "zone": zone, "lat": round(lat, 5), "lon": round(lon, 5)})
            n += 1
    with open(F_POINTS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "zone", "lat", "lon"]); w.writeheader(); w.writerows(points)
    print(f"{len(points)} points générés -> {F_POINTS}")
    return points


# ---------- 3. Lecture d'une réponse ----------
def aplatir(reponse):
    ligne = {}
    for nom, entrees in (reponse or {}).get("property", {}).items():
        for e in entrees if isinstance(entrees, list) else [entrees]:
            v = e.get("value")
            valeur, unite = (v.get("value"), v.get("unit")) if isinstance(v, dict) else (v, None)
            ligne[nom] = valeur
            if unite:
                ligne[f"{nom}_unite"] = unite
            inc = e.get("uncertainty") or []
            if inc and isinstance(inc, list) and isinstance(inc[0], dict):
                ligne[f"{nom}_min"] = inc[0].get("lower_bound")
                ligne[f"{nom}_max"] = inc[0].get("upper_bound")
    return ligne


# ---------- 4. Programme principal ----------
def main():
    s = Session()

    couches = s.get("/isdasoil/v2/layers")
    with open(os.path.join(DOSSIER, "isda_couches.json"), "w", encoding="utf-8") as f:
        json.dump(couches, f, ensure_ascii=False, indent=2)
    print("Liste des couches enregistrée -> isda_couches.json")

    points = generer_points()
    os.makedirs(F_BRUT, exist_ok=True)

    deja, lignes = set(), []
    if os.path.exists(F_SOL):
        with open(F_SOL, encoding="utf-8") as f:
            lignes = list(csv.DictReader(f))
        deja = {l["id"] for l in lignes}
        print(f"Reprise : {len(deja)} parcelles déjà collectées.")

    for i, p in enumerate(points, 1):
        if p["id"] in deja:
            continue
        print(f"[{i}/{len(points)}] {p['id']} {p['zone']} ({p['lat']}, {p['lon']})")
        rep = s.get("/isdasoil/v2/soilproperty",
                    params={"lat": p["lat"], "lon": p["lon"], "depth": PROFONDEUR})
        if rep is None:
            print("   abandon pour ce point (connexion). Relancez le script plus tard.")
            continue
        with open(os.path.join(F_BRUT, f"{p['id']}.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=2)
        lignes.append({**p, **aplatir(rep)})

        colonnes = []
        for l in lignes:
            colonnes += [c for c in l if c not in colonnes]
        with open(F_SOL, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=colonnes); w.writeheader(); w.writerows(lignes)
        time.sleep(ATTENTE)

    print(f"Terminé : {len(lignes)} parcelles dans {F_SOL}")


if __name__ == "__main__":
    main()