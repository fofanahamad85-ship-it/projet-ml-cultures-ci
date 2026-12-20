/**
 * Collecte des saisies et des retours de récolte - Google Apps Script.
 *
 * A coller dans l'éditeur Apps Script d'une feuille Google Sheets (Extensions > Apps Script),
 * puis à déployer comme « Application Web » (exécuter en tant que : moi ; accès : tout le monde).
 * Guide complet : 9_application/collecte/GUIDE_COLLECTE.md
 *
 * - Envoi public (site) : POST {type: "saisie" | "retour", ...}  -> ajoute une ligne.
 * - Administration      : POST {action: "lister" | "annoter" | "verifier", code: "..."}.
 *   Le code administrateur est stocké UNIQUEMENT dans les propriétés du script
 *   (Paramètres du projet > Propriétés du script > CODE_ADMIN), jamais dans le site ni dans le dépôt.
 */

var VARIABLES = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
                 "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"];
var COLONNES = {
  saisies: ["id", "horodatage", "type", "date", "lat", "lon", "saison"].concat(VARIABLES,
           ["origines", "recommandation", "fiabilite", "zone"]),
  retours: ["id", "horodatage", "type", "date", "lat", "lon", "saison", "annee"].concat(VARIABLES,
           ["culture", "rendement", "statut", "note_admin"])
};
var ESSAIS_MAX = 10;          // essais de code faux tolérés ...
var DUREE_BLOCAGE = 900;      // ... par période de 15 minutes

// Feuille de collecte : celle du projet si le script y est rattaché, sinon créée une fois
// (« Collecte cultures CI » dans le Drive) et retrouvée ensuite par son identifiant.
function classeur_() {
  var actif = SpreadsheetApp.getActiveSpreadsheet();
  if (actif) return actif;
  var props = PropertiesService.getScriptProperties(), id = props.getProperty("ID_CLASSEUR");
  if (id) return SpreadsheetApp.openById(id);
  var nouveau = SpreadsheetApp.create("Collecte cultures CI");
  props.setProperty("ID_CLASSEUR", nouveau.getId());
  return nouveau;
}

// A exécuter une fois depuis l'éditeur (bouton Exécuter) : autorise le script et crée la feuille.
function initialiser() {
  var c = classeur_();
  feuille_("saisies"); feuille_("retours");
  Logger.log("Feuille de collecte : " + c.getUrl());
  Logger.log("Code administrateur défini : " + (PropertiesService.getScriptProperties().getProperty("CODE_ADMIN") ? "oui" : "NON"));
}

function feuille_(nom) {
  var classeur = classeur_();
  var f = classeur.getSheetByName(nom);
  if (!f) {
    f = classeur.insertSheet(nom);
    f.appendRow(COLONNES[nom]);
    f.setFrozenRows(1);
  }
  return f;
}

function reponse_(objet) {
  return ContentService.createTextOutput(JSON.stringify(objet)).setMimeType(ContentService.MimeType.JSON);
}

// nombre ou vide ; texte court ; pas de formule (sécurité de la feuille)
function nombre_(x) { var n = Number(x); return (x === null || x === undefined || x === "" || !isFinite(n)) ? "" : n; }
function texte_(x, max) {
  var t = String(x === null || x === undefined ? "" : x).slice(0, max || 60);
  return /^[=+\-@]/.test(t) ? "'" + t : t;
}

function doGet() {
  return reponse_({ ok: true, service: "collecte cultures CI" });
}

function doPost(e) {
  var d;
  try { d = JSON.parse(e.postData.contents); } catch (err) { return reponse_({ ok: false, erreur: "requete illisible" }); }
  if (d.action) return administration_(d);
  if (d.type !== "saisie" && d.type !== "retour") return reponse_({ ok: false, erreur: "type inconnu" });

  var valeurs = d.valeurs || {};
  var ligne = {
    id: Utilities.getUuid().slice(0, 8), horodatage: new Date().toISOString(), type: d.type,
    date: texte_(d.date, 10), lat: nombre_(d.lat), lon: nombre_(d.lon),
    saison: d.saison === "petite_pluie" ? "petite_pluie" : "grande_pluie"
  };
  VARIABLES.forEach(function (v) { ligne[v] = nombre_(valeurs[v]); });
  var nom;
  if (d.type === "saisie") {
    nom = "saisies";
    ligne.origines = texte_(JSON.stringify(d.origines || {}), 400);
    ligne.recommandation = texte_((d.recommandation || []).join(" "), 80);
    ligne.fiabilite = texte_(d.fiabilite, 20);
    ligne.zone = texte_(d.zone, 40);
  } else {
    nom = "retours";
    ligne.annee = nombre_(d.annee);
    ligne.culture = texte_(d.culture, 50);
    ligne.rendement = ["bon", "moyen", "mauvais"].indexOf(d.rendement) >= 0 ? d.rendement : "";
    ligne.statut = "a_examiner";
    ligne.note_admin = "";
  }
  var verrou = LockService.getScriptLock();
  verrou.waitLock(10000);
  try {
    feuille_(nom).appendRow(COLONNES[nom].map(function (c) { return ligne[c] === undefined ? "" : ligne[c]; }));
  } finally { verrou.releaseLock(); }
  return reponse_({ ok: true });
}

function administration_(d) {
  var cache = CacheService.getScriptCache();
  var essais = Number(cache.get("essais_faux") || 0);
  if (essais >= ESSAIS_MAX) return reponse_({ ok: false, erreur: "trop d'essais, reessayez dans 15 minutes" });
  var code = PropertiesService.getScriptProperties().getProperty("CODE_ADMIN");
  if (!code || String(d.code) !== code) {
    cache.put("essais_faux", String(essais + 1), DUREE_BLOCAGE);
    return reponse_({ ok: false, erreur: "code administrateur incorrect" });
  }
  if (d.action === "verifier") return reponse_({ ok: true });
  if (d.action === "lister") return reponse_({ ok: true, saisies: lire_("saisies"), retours: lire_("retours") });
  if (d.action === "annoter") {
    var f = feuille_("retours"), donnees = f.getDataRange().getValues(), entete = donnees[0];
    var iId = entete.indexOf("id"), iStatut = entete.indexOf("statut"), iNote = entete.indexOf("note_admin");
    for (var r = 1; r < donnees.length; r++) {
      if (String(donnees[r][iId]) === String(d.id)) {
        if (["a_examiner", "valide", "douteux"].indexOf(d.statut) >= 0) f.getRange(r + 1, iStatut + 1).setValue(d.statut);
        if (d.note !== undefined) f.getRange(r + 1, iNote + 1).setValue(texte_(d.note, 500));
        return reponse_({ ok: true });
      }
    }
    return reponse_({ ok: false, erreur: "retour introuvable" });
  }
  return reponse_({ ok: false, erreur: "action inconnue" });
}

function lire_(nom) {
  var donnees = feuille_(nom).getDataRange().getValues();
  var entete = donnees.shift();
  return donnees.map(function (l) {
    var o = {};
    entete.forEach(function (c, i) { o[c] = l[i] instanceof Date ? l[i].toISOString() : l[i]; });
    return o;
  });
}
