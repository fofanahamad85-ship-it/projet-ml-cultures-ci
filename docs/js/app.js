/* Interface de l'application : onglets, formulaire, recommandation, retours de récolte. */
"use strict";

// Variables affichées (l'ordre des calculs suit celui de scaler.json)
const VARIABLES = {
  pluviometrie_annuelle: { libelle: "Pluviométrie annuelle", unite: "mm/an", groupe: "climat" },
  temperature_moy: { libelle: "Température moyenne", unite: "°C", groupe: "climat" },
  altitude: { libelle: "Altitude", unite: "m", groupe: "climat" },
  pente: { libelle: "Pente", unite: "%", groupe: "climat" },
  ph: { libelle: "pH (eau)", unite: "", groupe: "sol" },
  matiere_organique: { libelle: "Matière organique", unite: "%", groupe: "sol",
    unites: [["% de matière organique", 1], ["g/kg de carbone organique", 0.1724]] },
  azote_N: { libelle: "Azote total", unite: "g/kg", groupe: "sol" },
  phosphore_P: { libelle: "Phosphore assimilable", unite: "mg/kg", groupe: "sol" },
  potassium_K: { libelle: "Potassium échangeable", unite: "cmol/kg", groupe: "sol",
    unites: [["cmol/kg", 1], ["ppm (mg/kg)", 1 / 391]] },
  retention_eau_CRE: { libelle: "Rétention en eau", unite: "%", groupe: "sol" },
};
const NOM_VARIABLE = Object.assign({ saison_petite_pluie: "Saison" },
  Object.fromEntries(Object.entries(VARIABLES).map(([k, v]) => [k, v.libelle])));
const ORIGINES = { locale: "valeur locale", estimee: "estimée", saisie: "saisie" };
// Pictogramme et couleur de fond affichés tant que la photo de la culture n'est pas fournie
// (photos attendues dans assets/cultures/<code>.jpg, voir assets/LISEZ-MOI.md)
const PICTOS_CULTURES = {
  anacarde: ["🌰", "#f9e0c7"], arachide: ["🥜", "#f6e3c3"], banane_plantain: ["🍌", "#fff3b8"], cacao: ["🍫", "#ead2c0"],
  cafe: ["☕", "#e8d6c8"], coton: ["☁️", "#eef2f6"], gombo: ["🫛", "#dcefcf"], hevea: ["🌳", "#d5ead0"],
  igname: ["🍠", "#efd9c9"], mais: ["🌽", "#fff0b3"], manioc: ["🥔", "#f1e4cf"], mil: ["🌾", "#f6eabd"],
  niebe: ["🫘", "#f3dccf"], oignon: ["🧅", "#f6e0d6"], palmier_huile: ["🌴", "#d9eccf"], patate_douce: ["🍠", "#f8d9c4"],
  riz: ["🍚", "#eef3e2"], soja: ["🫘", "#eaf1cf"], sorgho: ["🌾", "#f4dfc0"], tomate: ["🍅", "#fbd5cf"],
};

let D = null;                                         // données chargées (modèle, grille, ...)
let carte = null;
const etat = { loc: null, champs: {}, dernierResultat: null };
const $ = (id) => document.getElementById(id);
const fn = { standardiser, predireForet };

function nombre(texte) {
  const t = String(texte).trim().replace(",", ".");
  if (t === "") return null;
  const x = Number(t);
  return Number.isFinite(x) ? x : NaN;
}
const fmt = (x, d = 2) => Number(x).toLocaleString("fr-FR", { maximumFractionDigits: d });
const pct = (x) => fmt(100 * x, 1) + " %";

// ------------------------------------------------------------------ onglets
document.querySelectorAll(".onglet").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".onglet").forEach((o) => {
    o.classList.toggle("actif", o === b);
    o.setAttribute("aria-selected", o === b);
  });
  document.querySelectorAll(".panneau").forEach((p) => (p.hidden = p.id !== b.dataset.onglet));
  if (carte && b.dataset.onglet === "recommandation") carte.rafraichir();
}));

// ------------------------------------------------------------------ champs de saisie
function creerChamp(code, conteneur, prefixe = "") {
  const v = VARIABLES[code];
  const div = document.createElement("div");
  div.className = "champ";
  const unite = v.unites
    ? '<select class="unite" id="' + prefixe + "u-" + code + '">' +
      v.unites.map(([u, f], i) => '<option value="' + f + '"' + (i === 0 ? " selected" : "") + ">" + u + "</option>").join("") +
      "</select>"
    : '<span class="unite-fixe">' + v.unite + "</span>";
  div.innerHTML = '<label for="' + prefixe + "v-" + code + '">' + v.libelle + "</label>" +
    '<div class="saisie"><input id="' + prefixe + "v-" + code + '" type="text" inputmode="decimal">' + unite +
    (prefixe ? "" : '<span class="origine" id="o-' + code + '"></span>') + "</div>" +
    (!prefixe && v.groupe === "sol"
      ? '<button type="button" class="bouton-lien" id="e-' + code + '">Utiliser la valeur estimée pour ma zone</button>' : "") +
    (prefixe ? "" : '<div class="controle" id="c-' + code + '"></div>');
  conteneur.appendChild(div);
}

/** Valeur d'un champ dans l'unité du modèle (null si vide, NaN si illisible). */
function lireValeur(code, prefixe = "") {
  const x = nombre($(prefixe + "v-" + code).value);
  const u = $(prefixe + "u-" + code);
  return x === null || Number.isNaN(x) || !u ? x : x * Number(u.value);
}

function ecrireValeur(code, valeur, origine) {
  $("v-" + code).value = valeur === null ? "" : String(Math.round(valeur * 1000) / 1000).replace(".", ",");
  if (VARIABLES[code].unites) $("u-" + code).selectedIndex = 0;   // valeur écrite dans l'unité du modèle
  etat.champs[code] = { origine: valeur === null ? null : origine };
  afficherOrigine(code);
  afficherControle(code);
}

function afficherOrigine(code) {
  const o = etat.champs[code] && etat.champs[code].origine;
  $("o-" + code).textContent = o ? ORIGINES[o] : "";
  $("o-" + code).className = "origine " + (o || "");
}

/** Contrôle d'un champ, avec les boutons de décision adaptés. Renvoie la liste des problèmes. */
function afficherControle(code) {
  const zone = $("c-" + code), ch = etat.champs[code] || {};
  zone.innerHTML = "";
  const x = lireValeur(code);
  if (x === null) return [];
  if (Number.isNaN(x)) {
    zone.innerHTML = '<p class="msg impossible">Nombre illisible : utilisez des chiffres, avec une virgule ou un point.</p>';
    return [{ niveau: "impossible" }];
  }
  const locale = etat.loc && etat.loc.parcelle && ch.origine === "saisie" ? etat.loc.parcelle[code] : null;
  const pb = controlerValeur(code, x, D.limites, { valeurLocale: locale, uniteGardee: ch.uniteGardee, confirmee: ch.confirmee });
  for (const p of pb) {
    const bloc = document.createElement("div");
    bloc.className = "msg " + p.niveau;
    bloc.innerHTML = "<strong>" + NIVEAUX[p.niveau].titre + "</strong> : " + p.message + " ";
    const bouton = (texte, action) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "bouton-lien"; b.textContent = texte;
      b.addEventListener("click", action);
      bloc.appendChild(b);
    };
    if (p.niveau === "unite") {
      bouton("Convertir", () => ecrireValeur(code, p.convertie, "saisie"));
      bouton("Garder ma valeur", () => { ch.uniteGardee = true; afficherControle(code); });
    }
    if (p.niveau === "incoherente") bouton("Confirmer ma valeur", () => { ch.confirmee = true; afficherControle(code); });
    bouton("Ignorer cette valeur", () => ecrireValeur(code, null, null));
    zone.appendChild(bloc);
  }
  return pb;
}

function brancherChamp(code) {
  const changer = () => {
    etat.champs[code] = { origine: $("v-" + code).value.trim() === "" ? null : "saisie" };
    afficherOrigine(code);
    afficherControle(code);
  };
  $("v-" + code).addEventListener("input", changer);
  if (VARIABLES[code].unites) $("u-" + code).addEventListener("change", changer);
  const e = $("e-" + code);
  if (e) e.addEventListener("click", () => {
    if (!etat.loc) { $("c-" + code).innerHTML = '<p class="msg rare">Indiquez d\'abord la localisation de la parcelle.</p>'; return; }
    if (etat.loc.horsGrille) {
      $("c-" + code).innerHTML = '<p class="msg rare">Pas de valeur estimée hors de la Côte d\'Ivoire : saisissez la valeur de votre analyse de sol.</p>';
      return;
    }
    ecrireValeur(code, etat.loc.parcelle[code], "estimee");
  });
}

// ------------------------------------------------------------------ localisation
function definirLocalisation(lat, lon, libelle) {
  const { parcelle, distance } = parcelleLaPlusProche(lat, lon, D.grille);
  // au-delà de 25 km de toute parcelle connue : hors de la Côte d'Ivoire (ou dans l'eau), pas de valeur locale
  const horsGrille = distance > DISTANCE_MAX_GRILLE_KM;
  etat.loc = { lat, lon, parcelle: horsGrille ? null : parcelle, distance, horsGrille };
  carte.placer(lat, lon);
  $("lat").value = fmt(lat, 5); $("lon").value = fmt(lon, 5);
  const texte = horsGrille
    ? (libelle ? libelle + " - " : "") + "ce point est hors de la zone couverte par les données (Côte d'Ivoire), " +
      "à " + fmt(distance, 0) + " km de la parcelle connue la plus proche. Aucune valeur n'est préremplie : " +
      "saisissez vos propres valeurs de climat, de relief et de sol (au moins deux parmi la pluviométrie, le pH, " +
      "la température et l'altitude)."
    : (libelle ? libelle + " - " : "") + "parcelle de référence " + parcelle.id + " à " + fmt(distance, 1) + " km.";
  $("info-localisation").textContent = texte;
  $("info-localisation").className = "info" + (horsGrille ? " alerte" : "");
  for (const code of Object.keys(VARIABLES)) {
    const o = etat.champs[code] && etat.champs[code].origine;
    if (horsGrille) {                                    // on retire les valeurs venues d'un autre lieu
      if (o === "locale" || o === "estimee") ecrireValeur(code, null, null); else afficherControle(code);
    } else if (VARIABLES[code].groupe === "climat" && o !== "saisie") ecrireValeur(code, parcelle[code], "locale");
    else if (o === "estimee") ecrireValeur(code, parcelle[code], "estimee");
    else afficherControle(code);
  }
  majSaison();
}

function effacerLocalisation() {
  etat.loc = null;
  carte.retirer();
  $("lat").value = ""; $("lon").value = ""; $("info-localisation").textContent = "";
  for (const code of Object.keys(VARIABLES)) {
    const o = etat.champs[code] && etat.champs[code].origine;
    if (o === "locale" || o === "estimee") ecrireValeur(code, null, null);
  }
  majSaison();
}

function majSaison() {
  const petite = $("saison").options[1];
  const nord = etat.loc && !etat.loc.horsGrille && etat.loc.lat >= 8;
  petite.disabled = Boolean(nord);
  if (nord && $("saison").value === "1") $("saison").value = "0";
  $("info-saison").textContent = nord
    ? "Au nord de 8° de latitude, il n'y a qu'une saison des pluies : la petite saison n'est pas proposée."
    : etat.loc && etat.loc.horsGrille
      ? "Hors de Côte d'Ivoire : choisissez la saison des pluies qui ressemble le plus à la vôtre (la grande " +
        "saison est la principale ; la petite est une seconde saison plus courte)."
      : "La petite saison des pluies n'existe qu'au sud de 8° de latitude.";
}

// ------------------------------------------------------------------ calcul de la recommandation
function calculer() {
  const msg = $("messages-calcul");
  msg.innerHTML = "";
  $("resultat").hidden = true;
  const ordre = D.scaler.variables;
  const valeurs = [], connues = [], horsDomaine = [], rares = [];
  let bloquant = false;
  for (const code of ordre) {
    const pb = afficherControle(code);
    if (pb.some((p) => NIVEAUX[p.niveau].bloquant)) bloquant = true;
    if (pb.some((p) => p.niveau === "hors_domaine")) horsDomaine.push(code);
    if (pb.some((p) => p.niveau === "rare")) rares.push(code);
    const x = lireValeur(code);
    valeurs.push(x === null || Number.isNaN(x) ? null : x);
    if (x !== null && !Number.isNaN(x)) connues.push(code);
  }
  if (bloquant) {
    msg.innerHTML = '<p class="msg impossible">Certaines valeurs sont à vérifier (voir les messages sous les champs) : ' +
      "corrigez-les, confirmez-les ou ignorez-les avant de lancer le calcul.</p>";
    return;
  }
  if (!minimumAtteint(Boolean(etat.loc && !etat.loc.horsGrille), connues)) {
    const manquantes = Object.keys(D.importance).filter((v) => v !== "saison_petite_pluie" && !connues.includes(v));
    const conseil = variablesAConseiller(manquantes, D.importance).map((v) => NOM_VARIABLE[v]);
    msg.innerHTML = '<p class="msg impossible">Pas assez d\'informations pour une recommandation fiable. ' +
      "Indiquez la localisation de la parcelle, ou au moins deux valeurs parmi la pluviométrie, le pH, " +
      "la température et l'altitude. Renseignez d'abord : <strong>" + conseil.join(", ") + "</strong>.</p>";
    return;
  }
  const saison = Number($("saison").value);
  valeurs.push(saison);
  const res = predireAvecManquants(valeurs, D, fn);
  // en petite saison, seules les cultures possibles en petite saison peuvent être recommandées
  const masque = D.modele.classes.map((c) => (saison === 1 && !D.cultures.petite_saison.includes(c) ? 0 : 1));
  const appliquer = (p) => {
    const q = p.map((x, i) => x * masque[i]), s = q.reduce((a, b) => a + b, 0);
    return s > 0 ? q.map((x) => x / s) : q;
  };
  const proba = appliquer(res.proba);
  const top = top3Indices(proba);
  const accord = res.versions.filter((v) => top3Indices(appliquer(v))[0] === top[0]).length / res.versions.length;
  const zone = zoneAgroEcologique(res.completes, D.kmeans);

  // fiabilité
  const impPos = Object.fromEntries(Object.entries(D.importance).map(([k, v]) => [k, Math.max(0, v)]));
  const total = Object.values(impPos).reduce((a, b) => a + b, 0);
  let couvert = impPos.saison_petite_pluie;
  for (const code of connues) couvert += impPos[code] * (etat.champs[code].origine === "estimee" ? 0.5 : 1);
  const couverture = couvert / total;
  const loinGrille = etat.loc && etat.loc.distance > DISTANCE_MAX_GRILLE_KM;
  const penalite = 0.15 * horsDomaine.length + (zone.atypique ? 0.2 : 0) + (loinGrille ? 0.2 : 0);
  const score = (couverture + accord) / 2 - penalite;
  const niveau = score >= 0.75 ? "Élevée" : score >= 0.5 ? "Moyenne" : "Faible";
  const raisons = ["Couverture des variables importantes : " + pct(couverture),
    "Accord entre les versions complétées : " + pct(accord) +
      (res.versions.length > 1 ? " (" + res.versions.length + " versions)" : " (aucune valeur manquante)")];
  if (horsDomaine.length) raisons.push(horsDomaine.length + " valeur(s) hors du domaine d'apprentissage : -" + fmt(0.15 * horsDomaine.length));
  if (zone.atypique) raisons.push("Parcelle atypique : -0,2");
  if (loinGrille) raisons.push("Parcelle hors de la zone couverte (Côte d'Ivoire) : -0,2");
  raisons.push("Score : " + fmt(score) + " (élevée à partir de 0,75, moyenne à partir de 0,5)");

  // affichage
  $("top3").innerHTML = '<div class="cartes-cultures">' + top.map((i, rang) => {
    const c = D.modele.classes[i];
    return '<article class="carte-culture' + (rang === 0 ? " premiere" : "") + '">' +
      '<div class="photo-culture" style="--teinte:' + (PICTOS_CULTURES[c] || ["🌱", "#dcedc8"])[1] + '">' +
      '<span class="picto-culture" aria-hidden="true">' + (PICTOS_CULTURES[c] || ["🌱"])[0] + "</span>" +
      '<img src="assets/cultures/' + c + '.jpg" alt="' + D.cultures.noms[c] + '" loading="lazy" onerror="this.remove()">' +
      '<span class="rang">' + (rang + 1) + "</span></div>" +
      '<div class="corps-culture"><h3>' + D.cultures.noms[c] + "</h3>" +
      '<div class="barre"><span style="width:' + (100 * proba[i]).toFixed(1) + '%"></span></div>' +
      '<p class="proba">' + pct(proba[i]) + " de probabilité</p></div></article>";
  }).join("") + "</div>";
  $("fiabilite").textContent = niveau;
  $("fiabilite").className = "fiabilite " + niveau.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  $("raisons").innerHTML = raisons.map((r) => "<li>" + r + "</li>").join("");
  $("zone").textContent = zone.nom + (zone.atypique ? " (parcelle atypique pour cette zone)" : "");
  const alertes = [];
  if (res.imputees.length) {
    alertes.push("Valeurs complétées à partir des " + res.versions.length + " parcelles les plus semblables : " +
      res.imputees.map((i) => NOM_VARIABLE[ordre[i]]).join(", ") + ".");
  }
  for (const c of horsDomaine) alertes.push(NOM_VARIABLE[c] + " : hors du domaine d'apprentissage, prudence.");
  for (const c of rares) alertes.push(NOM_VARIABLE[c] + " : valeur rare.");
  if (zone.atypique) {
    alertes.push("Cette parcelle est très différente des parcelles connues de sa zone : la proposition est moins sûre.");
  }
  if (loinGrille) {
    alertes.push("Parcelle hors de la zone couverte : le modèle a appris uniquement sur des parcelles de Côte " +
      "d'Ivoire. Sa réponse n'a de sens que si votre sol et votre climat ressemblent à ceux du pays ; " +
      "les valeurs signalées « hors du domaine » indiquent où ce n'est pas le cas.");
  }
  if (saison === 1) alertes.push("Petite saison des pluies : seules les cultures possibles en petite saison sont proposées.");
  $("alertes").innerHTML = alertes.length ? '<h3>Alertes</h3><ul class="liste-alertes">' +
    alertes.map((a) => "<li>" + a + "</li>").join("") + "</ul>" : "";
  $("resultat").hidden = false;
  $("info-envoi-saisie").textContent = "";
  etat.dernierResultat = {
    saison: saison === 1 ? "petite_pluie" : "grande_pluie",
    valeurs: Object.fromEntries(ordre.map((c, i) => [c, valeurs[i]])),
    origines: Object.fromEntries(connues.map((c) => [c, etat.champs[c].origine])),
    recommandation: top.map((i) => D.modele.classes[i]), fiabilite: niveau, zone: zone.nom,
  };
  $("resultat").scrollIntoView({ behavior: "smooth", block: "start" });
}

// ------------------------------------------------------------------ envoi anonyme (saisie et retour)
async function envoyer(donnees, zoneMessage) {
  if (!URL_COLLECTE) {
    zoneMessage.textContent = "La collecte n'est pas encore activée : rien n'a été envoyé. Merci quand même !";
    zoneMessage.className = "info";
    return;
  }
  zoneMessage.textContent = "Envoi en cours (quelques secondes)...";
  zoneMessage.className = "info";
  try {
    const rep = await fetch(URL_COLLECTE, { method: "POST", headers: { "Content-Type": "text/plain;charset=utf-8" },
      body: JSON.stringify(Object.assign({ date: new Date().toISOString().slice(0, 10) }, donnees)) });
    if (!rep.ok) throw new Error();
    const r = await rep.json().catch(() => ({ ok: true }));
    if (r.ok === false) throw new Error(r.erreur);
    zoneMessage.textContent = "Merci, vos informations ont été envoyées.";
    zoneMessage.className = "info";
    return true;
  } catch (e) {
    zoneMessage.textContent = "L'envoi n'a pas abouti (connexion ?). Vous pourrez réessayer plus tard.";
    zoneMessage.className = "info alerte";
  }
  return false;
}

const arrondiLoc = (x) => (x === null || x === undefined ? null : Math.round(x * 100) / 100);   // environ 1 km

function envoyerSaisie() {
  const zone = $("info-envoi-saisie");
  if (!$("consentement-saisie").checked) {
    zone.textContent = "Cochez la case de consentement pour envoyer votre saisie.";
    zone.className = "info alerte";
    return;
  }
  const r = etat.dernierResultat;
  envoyer(Object.assign({ type: "saisie", lat: arrondiLoc(etat.loc && etat.loc.lat),
    lon: arrondiLoc(etat.loc && etat.loc.lon) }, r), zone);
}

async function envoyerRetour(ev) {
  ev.preventDefault();
  const zone = $("r-messages"), erreurs = [];
  zone.innerHTML = "";
  const lat = nombre($("r-lat").value), lon = nombre($("r-lon").value);
  if ((lat !== null || lon !== null) && (!(lat >= 4 && lat <= 11) || !(lon >= -9 && lon <= -2))) {
    erreurs.push("Les coordonnées ne sont pas en Côte d'Ivoire (latitude 4 à 11, longitude -9 à -2).");
  }
  const annee = nombre($("r-annee").value);
  if (annee !== null && !(annee >= 2020 && annee <= new Date().getFullYear() + 1)) erreurs.push("Année invalide.");
  const valeurs = {};
  for (const code of D.scaler.variables) {
    const x = lireValeur(code, "r");
    if (x === null) continue;
    const pb = Number.isNaN(x) ? [{ niveau: "impossible", message: "nombre illisible" }]
      : controlerValeur(code, x, D.limites, { uniteGardee: true });
    const imp = pb.find((p) => p.niveau === "impossible");
    if (imp) erreurs.push(VARIABLES[code].libelle + " : " + imp.message);
    else valeurs[code] = x;
  }
  const culture = $("r-culture").value;
  if (!culture) erreurs.push("Indiquez la culture plantée.");
  const rendement = document.querySelector('input[name="r-rendement"]:checked');
  if (!rendement) erreurs.push("Indiquez le rendement obtenu.");
  if (!$("r-consentement").checked) erreurs.push("Cochez la case de consentement.");
  if (erreurs.length) {
    zone.innerHTML = '<ul class="msg impossible">' + erreurs.map((e) => "<li>" + e + "</li>").join("") + "</ul>";
    return;
  }
  const p = document.createElement("p");
  zone.appendChild(p);
  const envoye = await envoyer({ type: "retour", lat: arrondiLoc(lat), lon: arrondiLoc(lon), saison: $("r-saison").value, annee,
    valeurs, culture: culture === "autre" ? "autre:" + $("r-autre").value.trim().slice(0, 40) : culture,
    rendement: rendement.value }, p);
  // après un envoi réussi : formulaire remis à zéro, le message de remerciement reste affiché
  if (envoye) {
    $("form-retour").reset();
    $("r-autre-label").hidden = true;
    $("form-retour").querySelectorAll("details").forEach((d) => { d.open = false; });
    $("form-retour").querySelectorAll(".msg, .controle").forEach((m) => { m.innerHTML = ""; });
  }
}

// ------------------------------------------------------------------ onglet « Comment ça marche »
function remplirExplications() {
  const P = D.performances;
  document.querySelectorAll("[data-perf]").forEach((el) => {
    const v = el.dataset.perf.split(".").reduce((o, k) => o[k], P);
    el.textContent = typeof v === "number" && v < 1 ? pct(v) : typeof v === "string" ? (D.cultures.noms[v] || v) : fmt(v, 0);
  });
  const L = D.limites.ph;
  document.querySelector('[data-lim="ph"]').textContent = fmt(L.min, 1) + " à " + fmt(L.max, 1);
  $("table-partielles").querySelector("tbody").innerHTML = P.donnees_partielles.map((c) =>
    "<tr><td>" + c.cas + "</td><td>" + pct(c.top3) + "</td><td>" + pct(c.exactitude) + "</td></tr>").join("");
}

// ------------------------------------------------------------------ démarrage
async function demarrer() {
  $("lien-depot").href = URL_DEPOT;
  try {
    D = await chargerDonnees();
  } catch (e) {
    $("chargement").textContent = "Impossible de charger le modèle : " + e.message + " Rechargez la page.";
    return;
  }
  preparerReference(D, standardiser);
  for (const code of Object.keys(VARIABLES)) {
    creerChamp(code, $(VARIABLES[code].groupe === "climat" ? "champs-climat" : "champs-sol"));
    creerChamp(code, $("r-valeurs"), "r");
    etat.champs[code] = { origine: null };
    brancherChamp(code);
  }
  carte = creerCarte("carte", (lat, lon) => definirLocalisation(lat, lon, "Point choisi sur la carte"));
  $("btn-coordonnees").addEventListener("click", () => {
    const lat = nombre($("lat").value), lon = nombre($("lon").value);
    if (lat === null || lon === null || Number.isNaN(lat) || Number.isNaN(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
      $("info-localisation").textContent = "Coordonnées invalides : latitude entre -90 et 90, longitude entre -180 et 180.";
      $("info-localisation").className = "info alerte";
      return;
    }
    definirLocalisation(lat, lon, "Coordonnées saisies");
  });
  const chercher = async () => {
    const liste = $("resultats-recherche");
    liste.innerHTML = "<li>Recherche...</li>";
    try {
      const res = await rechercherLocalite($("recherche").value, D.localites);
      liste.innerHTML = res.length ? "" : "<li>Aucune localité trouvée.</li>";
      for (const r of res) {
        const li = document.createElement("li"), b = document.createElement("button");
        b.type = "button"; b.className = "bouton-lien"; b.textContent = r.nom;
        b.addEventListener("click", () => { liste.innerHTML = ""; definirLocalisation(r.lat, r.lon, r.nom.split(",")[0]); });
        li.appendChild(b); liste.appendChild(li);
      }
    } catch (e) {
      liste.innerHTML = "<li>" + e.message + "</li>";
    }
  };
  $("btn-recherche").addEventListener("click", chercher);
  $("recherche").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); chercher(); } });
  $("btn-effacer-loc").addEventListener("click", effacerLocalisation);
  $("btn-calculer").addEventListener("click", calculer);
  $("btn-envoyer-saisie").addEventListener("click", envoyerSaisie);
  $("btn-cre").addEventListener("click", () => {
    const s = nombre($("sable").value), a = nombre($("argile").value);
    let mo = lireValeur("matiere_organique");
    if ((mo === null || Number.isNaN(mo)) && etat.loc && etat.loc.parcelle) mo = etat.loc.parcelle.matiere_organique;
    if (!(s >= 0 && s <= 100) || !(a >= 0 && a <= 100) || s + a > 100 || !(mo >= 0 && mo <= 100)) {
      $("info-cre").textContent = "Saisissez le sable et l'argile (en %, total au plus 100) et la matière organique " +
        "(ou indiquez la localisation pour utiliser la valeur estimée).";
      return;
    }
    const S = s / 100, C = a / 100;                   // Saxton et Rawls (2006), comme dans 2_collecte/
    const t = -0.251 * S + 0.195 * C + 0.011 * mo + 0.006 * S * mo - 0.027 * C * mo + 0.452 * S * C + 0.299;
    const cre = (t + (1.283 * t ** 2 - 0.374 * t - 0.015)) * 100;
    ecrireValeur("retention_eau_CRE", Math.round(cre * 10) / 10, "saisie");
    $("info-cre").textContent = "Rétention en eau calculée : " + fmt(cre, 1) + " % (reportée dans le champ).";
  });
  // formulaire de retour de récolte
  $("r-localite").innerHTML += D.localites.map((l, i) => '<option value="' + i + '">' + l.nom + "</option>").join("");
  $("r-localite").addEventListener("change", () => {
    const l = D.localites[Number($("r-localite").value)];
    if (l) { $("r-lat").value = fmt(l.lat, 5); $("r-lon").value = fmt(l.lon, 5); }
  });
  $("r-culture").innerHTML = '<option value="">(choisir)</option>' +
    D.cultures.codes.map((c) => '<option value="' + c + '">' + D.cultures.noms[c] + "</option>").join("") +
    '<option value="autre">Autre culture</option>';
  $("r-culture").addEventListener("change", () => ($("r-autre-label").hidden = $("r-culture").value !== "autre"));
  $("r-annee").value = new Date().getFullYear();
  $("form-retour").addEventListener("submit", envoyerRetour);
  remplirExplications();
  majSaison();
  $("chargement").hidden = true;
}

demarrer();
