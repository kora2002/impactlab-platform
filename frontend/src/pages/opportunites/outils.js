// Libellés, droits et règles d'affichage de la veille des appels (IMPACT'LAB 360, M30) ; les codes sont ceux de l'API.
export const ROLES_LECTURE = ["direction", "responsable", "merl", "finances"];  // lisent et donnent leur avis
export const ROLES_SAISIE = ["direction", "responsable"];
export const ROLES_PIECES = ["direction", "finances", "responsable"];

export const STATUTS = {
  veille: "En veille", de: "Chez la DE", go: "Go", no_go: "No-Go", soumise: "Soumise", retenue: "Retenue", rejetee: "Rejetée", abandonnee: "Abandonnée",
};
export const NIVEAU_STATUT = { veille: "", de: "orange", go: "vert", no_go: "", soumise: "orange", retenue: "vert", rejetee: "rouge", abandonnee: "" };
export const TYPES = {
  appel_projets: "Appel à projets", appel_propositions: "Appel à propositions", appel_offres: "Appel d'offres de services", manifestation: "Manifestation d'intérêt",
};
export const ROLES_CONSORTIUM = { seul: "Seul", chef_de_file: "Chef de file", membre: "Membre" };
export const ROLES_PARTENAIRE = { chef_de_file: "Chef de file", membre: "Membre" };
export const TYPES_SOURCE = { bailleur: "Bailleur", portail: "Portail", ambassade: "Ambassade", fondation: "Fondation", autre: "Autre" };
export const TYPES_PIECE = {
  recepisse: "Récépissé de déclaration", attestation_fiscale: "Attestation fiscale", attestation_sociale: "Attestation sociale (CNPS)",
  etats_financiers: "États financiers", reference: "Attestation de référence", autre: "Autre",
};
export const TYPES_EVENEMENT = {
  accuse: "Accusé de réception", clarification: "Demande de clarification", negociation: "Négociation", resultat: "Résultat",
  debriefing: "Débriefing du bailleur", autre: "Autre",
};
export const AVIS = { go: "Go", no_go: "No-Go", reserve: "Réserve" };
export const ACTIVES = ["veille", "de", "go"];  // le dépôt reste à faire
