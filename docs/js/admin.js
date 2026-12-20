/* Page administrateur : lecture des données collectées, examen des retours, dérive, export.
 * Le code administrateur n'est jamais écrit dans le site : il est saisi, vérifié par le service
 * de collecte (Apps Script) et gardé seulement dans sessionStorage (effacé à la fermeture de l'onglet). */
"use strict";

const $ = (id) => document.getElementById(id);
const VARS = ["ph", "matiere_organique", "azote_N", "phosphore_P", "potassium_K", "retention_eau_CRE",
              "pluviometrie_annuelle", "altitude", "pente", "temperature_moy"];
const LIBELLES = { ph: "pH", matiere_organique: "Matière organique (%)", azote_N: "Azote (g/kg)",
  phosphore_P: "Phosphore (mg/kg)", potassium_K: "Potassium (cmol/kg)", retention_eau_CRE: "Rétention en eau (%)",
  pluviometrie_annuelle: "Pluviométrie (mm)", altitude: "Altitude (m)", pente: "Pente (%)", temperature_moy: "Température (°C)" };
const STATUTS = { a_examiner: "à examiner", valide: "validé", douteux: "douteux" };
const fn = { standardiser, predireForet };
let D = null, donnees = { saisies: [], retours: [] }, carte = null, couche = null, modeHorsLigne = false;

const echap = (t) => String(t === null || t === undefined ? "" : t)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const num = (x) => (x === "" || x === null || x === undefined || !isFinite(Number(x)) ? null : Number(x));
const fmt = (x, d = 1) => (x === null || x === undefined ? "-" : Number(x).toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: d }));
const nomCulture = (c) => (D && D.cultures.noms[c]) || (String(c).startsWith("autre:") ? "Autre : " + String(c).slice(6) : c || "-");

// ------------------------------------------------------------------ échanges avec le service de collecte
async function appelAdmin(corps) {
  const code = sessionStorage.getItem("code_admin");
  const rep = await fetch(URL_COLLECTE, { method: "POST", headers: { "Content-Type": "text/plain;charset=utf-8" },
    body: JSON.stringify(Object.assign({ code }, corps)) });
  const r = await rep.json();
  if (!r.ok) throw new Error(r.erreur || "erreur du service");
  return r;
}

async function connecter(ev) {
  ev.preventDefault();
  const info = $("info-connexion");
  if (!URL_COLLECTE) {
    info.textContent = "La collecte n'est pas encore activée (URL_COLLECTE vide dans js/config.js). Vous pouvez charger des fichiers CSV.";
    info.className = "info alerte";
    return;
  }
  sessionStorage.setItem("code_admin", $("code-admin").value);
  $("code-admin").value = "";
  info.textContent = "Vérification du code (environ 10 secondes)...";
  info.className = "info";
  try {
    await appelAdmin({ action: "verifier" });
    await ouvrirEspace();
  } catch (e) {
    sessionStorage.removeItem("code_admin");
    info.textContent = "Connexion refusée : " + e.message + ".";
    info.className = "info alerte";
  }
}

async function actualiser() {
  if (modeHorsLigne) return afficherTout();
  $("etat-donnees").textContent = "Chargement des données collectées (environ 10 secondes)...";
  const r = await appelAdmin({ action: "lister" });
  donnees = { saisies: r.saisies, retours: r.retours };
  afficherTout();
}

async function ouvrirEspace() {
  $("connexion").hidden = true;
  $("espace-admin").hidden = false;
    if (!D) {
    $("etat-donnees").textContent = "Chargement du modèle...";
    D = await chargerDonnees(["modele", "scaler", "kmeans", "grille", "reference", "limites", "cultures", "performances", "importance"]);
    preparerReference(D, standardiser);
  }
  await actualiser();
}

function deconnecter() {
  sessionStorage.removeItem("code_admin");
  location.reload();
}

// ------------------------------------------------------------------ fichiers CSV (mode hors ligne)
function lireCSV(texte) {
  const lignes = [];
  let ligne = [], champ = "", guillemets = false;
  for (let i = 0; i < texte.length; i++) {
    const c = texte[i];
    if (guillemets) {
      if (c === '"' && texte[i + 1] === '"') { champ += '"'; i++; }
      else if (c === '"') guillemets = false;
      else champ += c;
    } else if (c === '"') guillemets = true;
    else if (c === ",") { ligne.push(champ); champ = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && texte[i + 1] === "\n") i++;
      ligne.push(champ); champ = "";
      if (ligne.some((x) => x !== "")) lignes.push(ligne);
      ligne = [];
    } else champ += c;
  }
  if (champ !== "" || ligne.length) { ligne.push(champ); lignes.push(ligne); }
  const entete = lignes.shift() || [];
  return lignes.map((l) => Object.fromEntries(entete.map((c, i) => [c.trim(), l[i] === undefined ? "" : l[i]])));
}

async function chargerFichiers(ev) {
  for (const f of ev.target.files) {
    const lignes = lireCSV(await f.text());
    const type = (lignes[0] && lignes[0].type) || (f.name.includes("retour") ? "retour" : "saisie");
    lignes.forEach((l, i) => { l.id = l.id || type[0] + (i + 1); if (type === "retour") l.statut = l.statut || "a_examiner"; });
    donnees[type === "retour" ? "retours" : "saisies"] = lignes;
  }
  modeHorsLigne = true;
  await ouvrirEspace();
}

// ------------------------------------------------------------------ enrichissement : prédiction du modèle pour chaque retour
function enrichirRetour(r) {
  if (r._enrichi) return;
  const lat = num(r.lat), lon = num(r.lon);
  const valeurs = VARS.map((v) => num(r[v]));
  let parcelle = null;
  if (lat !== null && lon !== null) {
    let best = null, dmin = Infinity;
    const cos = Math.cos(lat * Math.PI / 180);
    for (const p of D.grille.lignes) {
      const d = Math.hypot((p.lat - lat) * 111.2, (p.lon - lon) * 111.2 * cos);
      if (d < dmin) { dmin = d; best = p; }
    }
    if (dmin <= DISTANCE_MAX_GRILLE_KM) parcelle = best;
  }
  // comme dans l'application : les valeurs manquantes sont prises dans la parcelle locale, sinon imputées
  const completes = valeurs.map((v, i) => (v !== null ? v : parcelle ? parcelle[VARS[i]] : null));
  const connues = completes.filter((v) => v !== null).length;
  r._enrichi = true;
  if (connues < 2) { r._top3 = []; r._zone = "-"; return; }
  completes.push(r.saison === "petite_pluie" ? 1 : 0);
  const res = predireAvecManquants(completes, D, fn);
  const idx = res.proba.map((p, i) => [p, i]).sort((a, b) => b[0] - a[0]).slice(0, 3).map((e) => e[1]);
  r._top3 = idx.map((i) => D.modele.classes[i]);
  r._zone = zoneAgroEcologique(res.completes, D.kmeans).nom;
  r._accord = r._top3.includes(r.culture);
}

function grilleObjets() {
  if (D.grille.lignes.length && !Array.isArray(D.grille.lignes[0])) return;
  const col = D.grille.colonnes;
  D.grille.lignes = D.grille.lignes.map((l) => Object.fromEntries(col.map((c, i) => [c, l[i]])));
}

// ------------------------------------------------------------------ affichage
// barres horizontales ; pour une culture, sa photo en vignette (pictogramme si la photo manque)
const TEINTES = ["#2f7a3e", "#3d85c6", "#e69138", "#8e5ea2", "#c0504d", "#4aa3a2", "#b8860b", "#6aa84f"];
function barres(cible, compte, max = 8, opts = {}) {
  const entrees = Object.entries(compte).sort((a, b) => b[1] - a[1]).slice(0, max);
  const haut = Math.max(1, ...entrees.map((e) => e[1]));
  $(cible).innerHTML = entrees.length ? entrees.map(([k, v], i) => {
    const vignette = opts.cultures && D.cultures.noms[k]
      ? `<span class="vignette" style="background:${TEINTES[i % TEINTES.length]}22"><img src="assets/cultures/${k}.jpg" alt="" onerror="this.remove()"></span>` : "";
    const nom = opts.cultures ? nomCulture(k) : k;
    return `<div class="barre-ligne${vignette ? " avec-photo" : ""}">${vignette}<span class="barre-nom" title="${echap(nom)}">${echap(nom)}</span>` +
      `<span class="barre-fond"><span class="barre-val" style="width:${(100 * v / haut).toFixed(1)}%;background:${opts.cultures ? "var(--couleur-principale)" : TEINTES[i % TEINTES.length]}"></span></span>` +
      `<span class="barre-nb">${v}</span></div>`;
  }).join("") : vide("Aucune donnée pour l'instant.");
}

const vide = (t) => `<div class="vide"><svg><use href="#i-sourire"/></svg><p>${t}</p></div>`;

// colonnes verticales (activité des 12 dernières semaines)
function colonnes(cible, compte) {
  const entrees = Object.entries(compte);
  const haut = Math.max(1, ...entrees.map((e) => e[1]));
  $(cible).innerHTML = entrees.length ? '<div class="histo">' + entrees.map(([k, v]) =>
    `<div class="histo-col" title="${echap(k)} : ${v}"><span class="histo-nb">${v}</span>` +
    `<span class="histo-barre" style="height:${Math.max(4, 100 * v / haut).toFixed(0)}%"></span><span class="histo-lib">${echap(k)}</span></div>`).join("") + "</div>"
    : vide("Aucune activité pour l'instant.");
}

function compter(liste, cle) {
  const c = {};
  for (const x of liste) { const k = cle(x); if (k) c[k] = (c[k] || 0) + 1; }
  return c;
}

function semaine(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return null;
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));   // lundi de la semaine
  return d.toISOString().slice(0, 10);
}

function afficherTout() {
  grilleObjets();
  donnees.retours.forEach(enrichirRetour);
  const S = donnees.saisies, R = donnees.retours;
  $("etat-donnees").textContent = (modeHorsLigne ? "Mode hors ligne (fichiers CSV)" : "Données en direct du service de collecte") +
    " · mis à jour le " + new Date().toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" });
  const aExaminer = R.filter((r) => r.statut === "a_examiner").length;
  const bons = R.filter((r) => r.rendement === "bon").length;
  const valides = R.filter((r) => r.statut === "valide" && r.rendement === "bon" && VARS.every((v) => num(r[v]) !== null)).length;
  const badge = $("badge-examiner");
  badge.hidden = aExaminer === 0; badge.textContent = aExaminer;
  const tuile = (icone, couleur, valeur, titre, detail = "") =>
    `<div class="chiffre ${couleur}"><span class="pastille-icone ${couleur}"><svg><use href="#${icone}"/></svg></span>` +
    `<div><strong>${valeur}</strong><span>${titre}</span>${detail}</div></div>`;
  const pct = Math.min(100, Math.round(100 * valides / 30));
  $("chiffres").innerHTML =
    tuile("a-saisie", "bleu", S.length, "Saisies") +
    tuile("a-panier", "jaune", R.length, "Retours de récolte") +
    tuile("a-loupe", "rouge", aExaminer, "À examiner") +
    tuile("a-pousse", "vert", bons, "Bons rendements") +
    tuile("a-modele", "ocre", valides + "<small> / 30</small>", "Prêts pour réentraîner",
      `<span class="jauge"><span style="width:${pct}%"></span></span>`);

  const sem = {};
  for (const x of S.concat(R)) { const k = semaine(x.horodatage || x.date); if (k) sem[k] = (sem[k] || 0) + 1; }
  colonnes("graph-semaines", Object.fromEntries(Object.entries(sem).sort().slice(-12)
    .map(([k, v]) => [k.slice(5).split("-").reverse().join("/"), v])));
  barres("graph-zones", compter(S.concat(R), (x) => x.zone || (x._zone !== "-" ? x._zone : "")));
  barres("graph-recos", compter(S, (x) => String(x.recommandation || "").split(" ")[0]), 6, { cultures: true });
  barres("graph-plantees", compter(R, (x) => x.culture), 6, { cultures: true });
  afficherCarte();
  remplirFiltres();
  afficherRetours();
  afficherDerive();
  afficherModele();
}

function afficherCarte() {
  if (!carte) {
    carte = L.map("carte-admin").setView([7.6, -5.5], 6);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      { maxZoom: 18, attribution: "&copy; contributeurs OpenStreetMap" }).addTo(carte);
  }
  if (couche) couche.remove();
  couche = L.layerGroup().addTo(carte);
  const couleurs = { bon: "#2f7a3e", moyen: "#e69138", mauvais: "#cc0000" };
  for (const s of donnees.saisies) {
    if (num(s.lat) === null) continue;
    L.circleMarker([num(s.lat), num(s.lon)], { radius: 5, color: "#3d85c6", weight: 1, fillOpacity: 0.5 })
      .bindPopup("Saisie : " + echap(String(s.recommandation || "").split(" ").map(nomCulture).join(", "))).addTo(couche);
  }
  for (const r of donnees.retours) {
    if (num(r.lat) === null) continue;
    L.circleMarker([num(r.lat), num(r.lon)], { radius: 7, color: "#333", weight: 1, fillColor: couleurs[r.rendement] || "#999", fillOpacity: 0.9 })
      .bindPopup(`Retour : ${echap(nomCulture(r.culture))}, rendement ${echap(r.rendement)} (${echap(r.annee)})`).addTo(couche);
  }
  setTimeout(() => carte.invalidateSize(), 50);
}

function remplirFiltres() {
  const remplir = (id, valeurs, libelle = (x) => x) => {
    const sel = $(id), actuel = sel.value;
    sel.length = 1;
    [...new Set(valeurs.filter((v) => v !== "" && v !== null && v !== undefined))].sort()
      .forEach((v) => sel.add(new Option(libelle(v), v)));
    sel.value = actuel;
  };
  remplir("f-culture", donnees.retours.map((r) => r.culture), nomCulture);
  remplir("f-zone", donnees.retours.map((r) => r._zone));
  remplir("f-annee", donnees.retours.map((r) => String(r.annee)));
}

function retoursFiltres() {
  const f = (id) => $(id).value;
  return donnees.retours.filter((r) =>
    (!f("f-culture") || r.culture === f("f-culture")) && (!f("f-rendement") || r.rendement === f("f-rendement")) &&
    (!f("f-zone") || r._zone === f("f-zone")) && (!f("f-saison") || r.saison === f("f-saison")) &&
    (!f("f-annee") || String(r.annee) === f("f-annee")) && (!f("f-statut") || r.statut === f("f-statut")) &&
    (!f("f-accord") || (f("f-accord") === "oui") === !!r._accord));
}

function lienRecherche(r) {
  const q = encodeURIComponent(`${nomCulture(r.culture)} rendement Côte d'Ivoire ${r._zone !== "-" ? r._zone.split(" - ")[1] || "" : ""}`);
  return `<a href="https://scholar.google.com/scholar?q=${q}" target="_blank" rel="noopener">articles</a> · ` +
         `<a href="https://www.google.com/search?q=${q}" target="_blank" rel="noopener">web</a>`;
}

function afficherRetours() {
  const liste = retoursFiltres();
  $("resume-retours").textContent = liste.length + " retour(s) affiché(s) sur " + donnees.retours.length + ".";
  $("table-retours").innerHTML = liste.length ? liste.map((r) => {
    const val = VARS.filter((v) => num(r[v]) !== null);
    const code = D.cultures.noms[r.culture] ? r.culture : "";
    const top = r._top3.length
      ? r._top3.map((c, i) => `<span class="puce-culture${c === r.culture ? " juste" : ""}">${i + 1}. ${echap(nomCulture(c))}</span>`).join("")
      : '<span class="petit">pas assez de données pour comparer</span>';
    const accord = !r._top3.length ? "" : r._accord
      ? '<span class="etiquette vert">dans le top 3 du modèle</span>' : '<span class="etiquette gris">hors du top 3</span>';
    return `<article class="carte-retour rendement-${echap(r.rendement)}">
      <div class="retour-photo">${code ? `<img src="assets/cultures/${code}.jpg" alt="" onerror="this.remove()">` : ""}
        <span class="pastille-${echap(r.rendement)}">${echap(r.rendement)}</span></div>
      <div class="retour-corps">
        <div class="retour-titre"><h3>${echap(nomCulture(r.culture))}</h3>${accord}</div>
        <p class="retour-meta"><svg><use href="#a-calendrier"/></svg>récolte ${echap(r.annee || "-")}, ${r.saison === "petite_pluie" ? "petite" : "grande"} saison
          <svg><use href="#a-carte"/></svg>${num(r.lat) !== null ? fmt(num(r.lat), 2) + ", " + fmt(num(r.lon), 2) : "lieu non indiqué"} · ${echap(r._zone)}
          <span class="petit">· reçu le ${echap(String(r.horodatage || r.date || "").slice(0, 10).split("-").reverse().join("/"))}</span></p>
        <p class="retour-top"><span class="petit">Le modèle aurait proposé :</span> ${top}</p>
        <details><summary>${val.length} valeur(s) de la parcelle sur 10</summary>
          <p class="petit">${val.length ? val.map((v) => `${LIBELLES[v]} : ${fmt(num(r[v]), 2)}`).join(" · ") : "Aucune valeur saisie : comparaison faite avec les valeurs locales de la grille."}</p></details>
      </div>
      <div class="retour-admin">
        <label>Statut <select data-id="${echap(r.id)}" class="sel-statut statut-${echap(r.statut)}">${Object.entries(STATUTS).map(([k, t]) =>
          `<option value="${k}"${r.statut === k ? " selected" : ""}>${t}</option>`).join("")}</select></label>
        <textarea data-id="${echap(r.id)}" class="note" rows="3" placeholder="Note : vérification, recherches...">${echap(r.note_admin)}</textarea>
        <div class="retour-actions"><button class="bouton-secondaire petit-bouton btn-note" data-id="${echap(r.id)}">Enregistrer</button>
          <span class="petit etat-note" data-id="${echap(r.id)}"></span></div>
        <p class="petit">Approfondir : ${lienRecherche(r)}</p>
      </div></article>`;
  }).join("") : '<div class="carte-bloc">' + vide("Aucun retour ne correspond à ces filtres.") + "</div>";
  document.querySelectorAll(".sel-statut").forEach((s) => s.addEventListener("change", () => {
    s.className = "sel-statut statut-" + s.value; annoter(s.dataset.id); }));
  document.querySelectorAll(".btn-note").forEach((b) => b.addEventListener("click", () => annoter(b.dataset.id)));

  const avec = donnees.retours.filter((r) => r._top3.length && r.statut !== "douteux");
  const groupe = (ok) => { const g = avec.filter((r) => !!r._accord === ok); return [g.length, g.filter((r) => r.rendement === "bon").length]; };
  const [n1, b1] = groupe(true), [n0, b0] = groupe(false);
  const jauge = (b, n, couleur) => `<div class="comparaison-val"><strong>${n ? Math.round(100 * b / n) + " %" : "-"}</strong>
    <span class="jauge large"><span style="width:${n ? 100 * b / n : 0}%;background:${couleur}"></span></span><span class="petit">${b} bon(s) sur ${n} retour(s)</span></div>`;
  $("analyse-accord").innerHTML = `<div class="comparaison">
    <div><h3>Culture dans le top 3</h3>${jauge(b1, n1, "var(--couleur-principale)")}</div>
    <div><h3>Culture hors du top 3</h3>${jauge(b0, n0, "#9a9087")}</div></div>
    ${n1 + n0 < 30 ? '<p class="petit">Moins de 30 retours : la différence n\'est pas encore significative.</p>' : ""}`;
}

async function annoter(id) {
  const r = donnees.retours.find((x) => String(x.id) === String(id));
  const statut = document.querySelector(`.sel-statut[data-id="${CSS.escape(id)}"]`).value;
  const note = document.querySelector(`.note[data-id="${CSS.escape(id)}"]`).value;
  const etat = document.querySelector(`.etat-note[data-id="${CSS.escape(id)}"]`);
  r.statut = statut; r.note_admin = note;
  if (modeHorsLigne) { etat.textContent = " gardé localement (exportez le CSV)"; return; }
  etat.textContent = " enregistrement...";
  try { await appelAdmin({ action: "annoter", id, statut, note }); etat.textContent = " enregistré"; }
  catch (e) { etat.textContent = " échec : " + e.message; }
}

function afficherDerive() {
  const lignes = donnees.saisies.concat(donnees.retours.filter((r) => r.statut !== "douteux"));
  const iVar = (v) => D.reference.colonnes.indexOf(v);
  const corps = VARS.map((v) => {
    const vals = lignes.map((l) => num(l[v])).filter((x) => x !== null);
    const ref = D.reference.lignes.map((l) => l[iVar(v)]);
    const mRef = ref.reduce((a, b) => a + b, 0) / ref.length;
    const sRef = Math.sqrt(ref.reduce((a, b) => a + (b - mRef) ** 2, 0) / (ref.length - 1));
    const lim = D.limites[v];
    if (!vals.length) return `<tr><td>${LIBELLES[v]}</td><td>0</td><td>-</td><td>${fmt(mRef, 2)}</td><td>-</td><td>-</td><td></td></tr>`;
    const m = vals.reduce((a, b) => a + b, 0) / vals.length;
    const hors = 100 * vals.filter((x) => x < lim.min || x > lim.max).length / vals.length;
    const ecart = (m - mRef) / sRef;
    const alerte = hors > 20 || Math.abs(ecart) > 0.5;
    return `<tr${alerte ? ' class="alerte-ligne"' : ""}><td>${LIBELLES[v]}</td><td>${vals.length}</td><td>${fmt(m, 2)}</td>
      <td>${fmt(mRef, 2)}</td><td>${fmt(ecart, 2)}</td><td>${fmt(hors, 0)} %</td><td>${alerte ? "à surveiller" : "normal"}</td></tr>`;
  }).join("");
  $("table-derive").innerHTML = "<thead><tr><th>Variable</th><th>Valeurs reçues</th><th>Moyenne reçue</th><th>Moyenne apprentissage</th>" +
    "<th>Écart (écarts-types)</th><th>Hors domaine</th><th>État</th></tr></thead><tbody>" + corps + "</tbody>";
}

function afficherModele() {
  const P = D.performances, pc = (x) => Math.round(100 * x) + " %";
  const tuile = (v, t, d) => `<div class="score"><strong>${v}</strong><span>${t}</span><small>${d}</small></div>`;
  $("etat-modele").innerHTML = `<h2><span class="pastille-icone vert"><svg><use href="#a-modele"/></svg></span>Modèle en service</h2>
    <p>Forêt aléatoire de <strong>${D.modele.arbres.length} arbres</strong>, ${D.modele.classes.length} cultures,
      apprise sur <strong>${P.lignes_apprentissage}</strong> exemples. Scores mesurés sur ${P.lignes_test} parcelles de ${P.zones_test} zones jamais vues :</p>
    <div class="scores">
      ${tuile(pc(P.test.top3), "Top 3", "la bonne culture parmi les 3 proposées")}
      ${tuile(pc(P.test.acceptable), "Acceptable", "1re proposition parmi les 3 cultures adaptées")}
      ${tuile(pc(P.test.exactitude), "Exactitude", "1re proposition exacte")}
      ${tuile(pc(P.test.f1_macro), "F1 macro", "moyenne des 20 cultures")}
    </div>
    <p class="petit">Référence (toujours « ${echap(nomCulture(P.reference_culture))} ») : top 3 ${pc(P.reference.top3)}.
      Réentraînement : à partir de 30 retours « bon », validés et complets, exporter retours.csv puis lancer
      <code>python 9_application/apprentissage_continu.py</code> (ou le workflow GitHub « reentrainement ») ;
      le nouveau modèle n'est publié que s'il ne fait pas moins bien sur le jeu de test.</p>`;
}

// ------------------------------------------------------------------ export CSV (format de apprentissage_continu.py)
function telecharger(nom, colonnes, lignes) {
  const cellule = (x) => { const t = x === null || x === undefined ? "" : String(x); return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t; };
  const texte = [colonnes.join(",")].concat(lignes.map((l) => colonnes.map((c) => cellule(l[c])).join(","))).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + texte], { type: "text/csv;charset=utf-8" }));
  a.download = nom;
  a.click();
  $("info-export").textContent = nom + " : " + lignes.length + " ligne(s) exportée(s).";
}

function exporterRetours(validesSeulement) {
  const lignes = donnees.retours.filter((r) => r.statut !== "douteux" && (!validesSeulement || r.statut === "valide"));
  telecharger("retours.csv", ["type", "date", "lat", "lon", "saison", "annee"].concat(VARS, ["culture", "rendement", "statut", "note_admin"]),
    lignes.map((r) => Object.assign({}, r, { type: "retour" })));
}

// ------------------------------------------------------------------ démarrage
function changerOnglet(nom) {
  document.querySelectorAll("#admin-onglets .onglet").forEach((b) => b.classList.toggle("actif", b.dataset.onglet === nom));
  document.querySelectorAll("[data-panneau]").forEach((p) => { p.hidden = p.dataset.panneau !== nom; });
  const b = document.querySelector(`#admin-onglets .onglet[data-onglet="${nom}"]`);
  $("titre-panneau").textContent = b.firstChild.nextSibling.textContent;
  if (nom === "tableau" && carte) setTimeout(() => carte.invalidateSize(), 50);
}

document.addEventListener("DOMContentLoaded", () => {
  $("form-connexion").addEventListener("submit", connecter);
  $("fichiers-csv").addEventListener("change", chargerFichiers);
  $("btn-actualiser").addEventListener("click", () => actualiser().catch((e) => { $("etat-donnees").textContent = "Échec : " + e.message; }));
  $("btn-deconnexion").addEventListener("click", deconnecter);
  document.querySelectorAll("#admin-onglets .onglet").forEach((b) => b.addEventListener("click", () => changerOnglet(b.dataset.onglet)));
  document.querySelectorAll(".filtres select").forEach((s) => s.addEventListener("change", afficherRetours));
  $("btn-export-saisies").addEventListener("click", () => telecharger("saisies.csv",
    ["type", "date", "lat", "lon", "saison"].concat(VARS, ["recommandation", "fiabilite", "zone"]),
    donnees.saisies.map((s) => Object.assign({}, s, { type: "saisie" }))));
  $("btn-export-retours").addEventListener("click", () => exporterRetours(true));
  $("btn-export-tous").addEventListener("click", () => exporterRetours(false));
  // session déjà ouverte dans cet onglet
  if (URL_COLLECTE && sessionStorage.getItem("code_admin")) ouvrirEspace().catch(() => deconnecter());
});
