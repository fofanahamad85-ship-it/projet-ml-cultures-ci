/* Valeurs manquantes : imputation par les plus proches voisins, puis moyenne des prédictions.
 * Même méthode que dans 9_application/export_modele.py (tableau des données partielles). */
"use strict";

const K_VOISINS = 10;

/** Prépare la référence standardisée une seule fois (1 437 lignes). */
function preparerReference(D, standardiserFn) {
  D.referenceStd = D.reference.lignes.map((l) => standardiserFn(l, D.scaler));
}

/**
 * valeurs : tableau de 11 valeurs brutes (null = manquante), la saison (indice 10) est toujours connue.
 * Renvoie { proba, versions (probabilités de chaque version), completes (valeurs brutes moyennes), imputees }.
 */
function predireAvecManquants(valeurs, D, fn) {
  const connues = [], manquantes = [];
  valeurs.forEach((v, i) => (v === null || v === undefined || Number.isNaN(v) ? manquantes : connues).push(i));
  const xStd = fn.standardiser(valeurs.map((v) => (v === null || v === undefined ? 0 : v)), D.scaler);
  if (manquantes.length === 0) {
    const p = fn.predireForet(xStd, D.modele);
    return { proba: p, versions: [p], completes: valeurs.slice(0, 10), imputees: [] };
  }
  // distance euclidienne sur les variables connues standardisées
  const dist = D.referenceStd.map((r, j) => {
    let s = 0;
    for (const i of connues) s += (r[i] - xStd[i]) ** 2;
    return [Math.sqrt(s), j];
  });
  dist.sort((a, b) => a[0] - b[0] || a[1] - b[1]);  // égalités départagées par l'ordre des lignes
  const voisins = dist.slice(0, K_VOISINS).map((e) => e[1]);
  const versions = [], completes = new Array(10).fill(0);
  for (const j of voisins) {
    const version = xStd.slice();
    for (const i of manquantes) version[i] = D.referenceStd[j][i];
    versions.push(fn.predireForet(version, D.modele));
    for (let i = 0; i < 10; i++) {
      completes[i] += (manquantes.includes(i) ? D.reference.lignes[j][i] : valeurs[i]) / voisins.length;
    }
  }
  const proba = versions[0].map((_, c) => versions.reduce((s, v) => s + v[c], 0) / versions.length);
  return { proba, versions, completes, imputees: manquantes.filter((i) => i < 10) };
}

/** Zone agro-écologique (K-means) et atypicité à partir des 10 valeurs brutes complétées. */
function zoneAgroEcologique(completes, kmeans) {
  const z = completes.map((v, i) => (v - kmeans.moyenne[i]) / kmeans.ecart_type[i]);
  const distances = kmeans.centres.map((c) => Math.sqrt(c.reduce((s, ci, i) => s + (ci - z[i]) ** 2, 0)));
  const groupe = distances.indexOf(Math.min(...distances));
  return { groupe, nom: kmeans.noms[String(groupe)], distance: distances[groupe],
           atypique: distances[groupe] > kmeans.seuil_atypique };
}

if (typeof module !== "undefined") module.exports = { K_VOISINS, preparerReference, predireAvecManquants, zoneAgroEcologique };
