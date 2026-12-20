/* Localisation de la parcelle : carte (Leaflet + OpenStreetMap), coordonnées, recherche d'une localité. */
"use strict";

/** Distance en kilomètres entre deux points (formule de haversine). */
function distanceKm(lat1, lon1, lat2, lon2) {
  const r = Math.PI / 180, dLat = (lat2 - lat1) * r, dLon = (lon2 - lon1) * r;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(a));
}

/** Parcelle de la grille la plus proche : { parcelle (objet colonne -> valeur), distance (km) }. */
function parcelleLaPlusProche(lat, lon, grille) {
  let meilleure = null, dmin = Infinity;
  for (const l of grille.lignes) {
    const d = distanceKm(lat, lon, l[1], l[2]);
    if (d < dmin) { dmin = d; meilleure = l; }
  }
  const parcelle = {};
  grille.colonnes.forEach((c, i) => (parcelle[c] = meilleure[i]));
  return { parcelle, distance: dmin };
}

/** Texte sans accents ni majuscules, pour comparer des noms de lieux. */
function normaliser(t) {
  return t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}

/** Recherche d'abord dans la liste des chefs-lieux, puis sur Nominatim (Côte d'Ivoire, puis monde entier). */
async function rechercherLocalite(texte, localites) {
  const q = normaliser(texte);
  if (!q) return [];
  const locales = localites.filter((l) => normaliser(l.nom).includes(q) || normaliser(l.region).includes(q))
    .map((l) => ({ nom: l.nom + " (région " + l.region + ")", lat: l.lat, lon: l.lon }));
  if (locales.length) return locales;
  // Nominatim : d'abord en Côte d'Ivoire, puis dans le monde entier si rien n'est trouvé
  for (const pays of ["ci", null]) {
    const params = { q: texte, format: "json", limit: "5", "accept-language": "fr" };
    if (pays) params.countrycodes = pays;
    const rep = await fetch("https://nominatim.openstreetmap.org/search?" + new URLSearchParams(params));
    if (!rep.ok) throw new Error("Recherche indisponible pour le moment.");
    const res = await rep.json();
    if (res.length) return res.map((r) => ({ nom: r.display_name, lat: Number(r.lat), lon: Number(r.lon) }));
    if (pays) await new Promise((r) => setTimeout(r, 1100));   // au plus une requête par seconde
  }
  return [];
}

/** Carte de la Côte d'Ivoire ; surClic(lat, lon) est appelée à chaque clic. */
function creerCarte(idElement, surClic) {
  const carte = L.map(idElement).setView([7.6, -5.5], 6);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18, attribution: "&copy; contributeurs d'OpenStreetMap" }).addTo(carte);
  let marqueur = null;
  carte.on("click", (e) => surClic(e.latlng.lat, e.latlng.lng));
  return {
    placer(lat, lon) {
      if (marqueur) marqueur.setLatLng([lat, lon]); else marqueur = L.marker([lat, lon]).addTo(carte);
      carte.setView([lat, lon], Math.max(carte.getZoom(), 8));
    },
    retirer() { if (marqueur) { carte.removeLayer(marqueur); marqueur = null; } },
    rafraichir() { carte.invalidateSize(); },
  };
}

if (typeof module !== "undefined") module.exports = { distanceKm, parcelleLaPlusProche, normaliser, rechercherLocalite };
