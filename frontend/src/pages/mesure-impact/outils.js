// Mesure d'impact et ROI (IMPACT'LAB 360, module M26) : libellés et droits partagés par les écrans.
export const ROLES_SAISIE = ["direction", "merl", "responsable"];
export const ROLES_VALEURS = ["direction", "merl", "finances"];
export const ROLES_REGLAGE = ["direction", "finances"];

export const VAGUES = { 0: "Référence", 12: "12 mois", 24: "24 mois", 36: "36 mois" };
export const STATUTS = { a_faire: "À faire", repondue: "Répondue", injoignable: "Injoignable", refus: "Refus" };
export const ETATS = {
  a_relancer: ["À relancer", "orange"], a_venir: ["À venir", ""], repondue: ["Répondue", "vert"],
  injoignable: ["Injoignable", "rouge"], refus: ["Refus", "rouge"],
};
export const EMPLOIS = { salarie: "Salarié(e)", auto_emploi: "Auto-emploi", sans_emploi: "Sans emploi", etudes: "En études ou en formation" };
export const GROUPES = { suivi: "Suivi", comparaison: "Comparaison" };
export const CRITERES = { sexe: "Sexe", age: "Tranche d'âge", handicap: "Handicap", vulnerabilite: "Vulnérabilité" };
export const MODALITES = {
  ensemble: "Ensemble", femme: "Femmes", homme: "Hommes", inconnu: "Non renseigné", oui: "Oui", non: "Non",
  moins_18: "Moins de 18 ans", "18_24": "18 à 24 ans", "25_35": "25 à 35 ans", plus_35: "Plus de 35 ans",
};
export const SOURCES = {
  saisie: "Quantité saisie", emploi: "Personnes en emploi (enquêtes)", entreprises: "Entreprises actives (enquêtes)", emplois: "Emplois créés (enquêtes)",
};
export const METHODES = { contribution: "Analyse de contribution", recolte: "Récolte des effets", cps: "Changement le plus significatif" };
export const SCENARIOS = { bas: "Bas", central: "Central", haut: "Haut" };
export const AJUSTEMENTS = [
  ["aubaine", "Effet d'aubaine (%)"], ["deplacement", "Effet de déplacement (%)"], ["attribution", "Part attribuable à d'autres (%)"],
  ["degressivite", "Dégressivité annuelle (%)"], ["actualisation", "Taux d'actualisation (%)"],
];

// Ratio sans unité (ROI, SROI, levier) : virgule décimale, tiret si vide
export const ratio = (v) => (v === null || v === undefined ? "—" : v.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
export const pourcent = (v) => (v === null || v === undefined ? "—" : `${v} %`);
