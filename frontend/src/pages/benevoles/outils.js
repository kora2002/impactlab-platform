// Libellés et droits des bénévoles (IMPACT'LAB 360, M14) ; les codes sont ceux de l'API.
export const ROLES_SUIVI = ["direction", "responsable"];
export const ROLES_INDEMNITES = ["direction", "finances"];
export const STATUTS = { actif: "Actif", inactif: "Inactif" };
export const NATURES = { transport: "Transport", restauration: "Restauration", logement: "Logement", autre: "Autre" };
export const BASES = { justificatif: "Sur justificatif", bareme: "Barème interne" };

export const nomComplet = (b) => [b.prenom, b.nom].filter(Boolean).join(" ");
export const heures = (h) => `${Number(h).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} h`;
export const debutAnnee = () => `${new Date().getFullYear()}-01-01`;
