/* Contrôle des valeurs saisies. Aucune valeur n'est jamais modifiée en silence :
 * chaque problème est signalé, et c'est l'utilisateur qui décide (corriger, convertir, confirmer ou ignorer). */
"use strict";

const NIVEAUX = {
  impossible: { ordre: 1, bloquant: true, titre: "Valeur impossible" },
  unite: { ordre: 2, bloquant: true, titre: "Unité probablement erronée" },
  incoherente: { ordre: 3, bloquant: true, titre: "Écart important avec la valeur locale" },
  hors_domaine: { ordre: 4, bloquant: false, titre: "Hors du domaine d'apprentissage" },
  rare: { ordre: 5, bloquant: false, titre: "Valeur rare" },
};

function fmtControle(x) {
  return Number(x).toLocaleString("fr-FR", { maximumFractionDigits: 3 });
}

/**
 * Contrôle une valeur. options : { valeurLocale, uniteGardee (l'utilisateur garde son unité),
 * confirmee (l'utilisateur confirme l'écart avec la valeur locale) }.
 * Renvoie la liste des problèmes, du plus grave au moins grave.
 */
function controlerValeur(variable, valeur, limites, options = {}) {
  const L = limites[variable], u = L.unite ? " " + L.unite : "";
  const pb = [];
  const [pmin, pmax] = L.physique;
  if ((pmin !== null && valeur < pmin) || (pmax !== null && valeur > pmax)) {
    pb.push({ niveau: "impossible", message: "La valeur " + fmtControle(valeur) + u + " est physiquement impossible" +
      " (limites : " + fmtControle(pmin) + (pmax !== null ? " à " + fmtControle(pmax) : " ou plus") + u +
      "). Corrigez-la ou videz le champ." });
    return pb;                                       // inutile d'aller plus loin
  }
  const ud = L.unite_douteuse;
  if (ud && valeur > ud.seuil && !options.uniteGardee) {
    const convertie = ud.diviseur ? valeur / ud.diviseur : valeur * ud.multiplicateur;
    pb.push({ niveau: "unite", convertie, message: "Une valeur de " + fmtControle(valeur) + u + " est très élevée : " +
      "elle est probablement exprimée en " + ud.unite + ". Convertie, elle vaut " + fmtControle(convertie) + u + "." });
  }
  if (options.valeurLocale !== undefined && options.valeurLocale !== null && !options.confirmee &&
      Math.abs(valeur - options.valeurLocale) > 3 * L.iqr) {
    pb.push({ niveau: "incoherente", message: "La valeur saisie (" + fmtControle(valeur) + u + ") est très différente de " +
      "la valeur connue pour ce lieu (" + fmtControle(options.valeurLocale) + u + "). Confirmez-la si elle est juste." });
  }
  if (valeur < L.min || valeur > L.max) {
    pb.push({ niveau: "hors_domaine", message: "Le modèle n'a jamais vu de valeur pareille (domaine appris : " +
      fmtControle(L.min) + " à " + fmtControle(L.max) + u + "). Elle est acceptée, mais la fiabilité est réduite." });
  } else if (valeur < L.bas_3iqr || valeur > L.haut_3iqr) {
    pb.push({ niveau: "rare", message: "Valeur rare dans les données d'apprentissage." });
  }
  return pb.sort((a, b) => NIVEAUX[a.niveau].ordre - NIVEAUX[b.niveau].ordre);
}

/** Règle du minimum : la localisation, ou au moins 2 valeurs parmi pluviométrie, pH, température, altitude. */
function minimumAtteint(localisationConnue, valeursConnues) {
  const cles = ["pluviometrie_annuelle", "ph", "temperature_moy", "altitude"];
  return localisationConnue || cles.filter((v) => valeursConnues.includes(v)).length >= 2;
}

/** Les n variables manquantes qui amélioreraient le plus la réponse (importance par permutation). */
function variablesAConseiller(manquantes, importance, n = 3) {
  return manquantes.filter((v) => v in importance).sort((a, b) => importance[b] - importance[a]).slice(0, n);
}

if (typeof module !== "undefined") module.exports = { NIVEAUX, controlerValeur, minimumAtteint, variablesAConseiller };
