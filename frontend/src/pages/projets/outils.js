// Libellés du module Projets (IMPACT'LAB 360, M09 à M11) ; les codes sont ceux de l'API.
export const PHASES = {
  identification: "Identification", formulation: "Formulation", demarrage: "Démarrage",
  execution: "Exécution et suivi", cloture: "Évaluation et clôture",
};
export const TYPES_FINANCEMENT = { bailleur: "Bailleur", cofinancement: "Cofinancement", fonds_propres: "Fonds propres" };
export const STATUTS = { a_faire: "À faire", en_cours: "En cours", en_validation: "En validation", termine: "Terminé" };
export const NIVEAU_STATUT = { a_faire: "", en_cours: "orange", en_validation: "orange", termine: "vert" };
export const DEVISES = ["XOF", "EUR", "USD"];

// Conventions et tranches : mêmes rôles que la page Financements
export const ROLES_FINANCES = ["direction", "finances"];

export const aujourdHui = () => new Date().toISOString().slice(0, 10);

/** Avancement de 0 à 100 → « 65 % ». */
export const pourcent = (v) => (v === null || v === undefined ? "—" : `${Math.round(v)} %`);

// Les cartes de chiffres passent à la ligne sur un écran étroit au lieu de tronquer les montants
export const grilleChiffres = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: "1rem", marginBottom: "1rem" };
export const etiquette = { fontSize: "13px", color: "var(--texte-doux)" };
export const formLigne = { display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "end", ...etiquette };
