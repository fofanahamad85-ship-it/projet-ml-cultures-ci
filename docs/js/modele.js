/* Chargement des données exportées et prédiction de la forêt aléatoire, entièrement dans le navigateur. */
"use strict";

const FICHIERS_DONNEES = ["modele", "scaler", "kmeans", "grille", "reference", "limites", "cultures",
  "importance", "performances", "localites"];

/** Charge les fichiers JSON de data/ et renvoie un objet { modele, scaler, ... }. */
async function chargerDonnees(noms = FICHIERS_DONNEES, dossier = "data/") {
  const D = {};
  // fichiers chargés l'un après l'autre (certains petits serveurs coupent les connexions simultanées),
  // avec jusqu'à 5 tentatives par fichier pour les connexions instables
  for (const nom of noms) {
    for (let essai = 1; ; essai++) {
      try {
        const rep = await fetch(dossier + nom + ".json");
        if (!rep.ok) throw new Error("Fichier introuvable : " + nom + ".json");
        D[nom] = await rep.json();
        break;
      } catch (e) {
        if (essai >= 5) throw e;
        await new Promise((r) => setTimeout(r, 1000 * essai));
      }
    }
  }
  return D;
}

/** Standardise 11 valeurs brutes (10 variables + saison 0/1) avec le scaler de l'entraînement. */
function standardiser(valeurs, scaler) {
  return valeurs.map((v, i) => (i < scaler.moyenne.length ? (v - scaler.moyenne[i]) / scaler.ecart_type[i] : v));
}

/** Probabilités de la forêt pour une parcelle standardisée (moyenne des probabilités des arbres).
 *  Les valeurs sont arrondies en float32 avant comparaison, exactement comme dans scikit-learn. */
function predireForet(xStd, modele) {
  const x = xStd.map(Math.fround);
  const proba = new Array(modele.classes.length).fill(0);
  for (const a of modele.arbres) {
    let n = 0;
    while (a.left[n] !== -1) n = x[a.feature[n]] <= a.threshold[n] ? a.left[n] : a.right[n];
    const f = a.feuilles[n];
    for (let k = 0; k < f.length; k += 2) proba[f[k]] += f[k + 1];
  }
  return proba.map((p) => p / modele.arbres.length);
}

/** Indices des 3 plus grandes probabilités (ordre décroissant, égalités départagées par l'indice). */
function top3Indices(proba) {
  return proba.map((p, i) => [p, i]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, 3).map((e) => e[1]);
}

if (typeof module !== "undefined") module.exports = { chargerDonnees, standardiser, predireForet, top3Indices };
