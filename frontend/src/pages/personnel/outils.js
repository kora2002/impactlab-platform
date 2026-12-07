// Libellés du personnel (IMPACT'LAB 360, M15) ; les codes sont ceux de l'API.
export const CONTRATS = { cdi: "CDI", cdd: "CDD", stage: "Stage", convention: "Convention" };
export const SEXES = { F: "Femme", H: "Homme" };
export const ABSENCES = { conge: "Congé annuel", autorisation: "Autorisation d'absence", maladie: "Arrêt maladie", autre: "Autre absence" };
export const STATUTS_FEUILLE = { brouillon: "Brouillon", soumise: "Soumise", validee: "Validée", rejetee: "Rejetée" };
export const STATUTS_ABSENCE = { demandee: "Demandée", validee: "Validée", refusee: "Refusée", annulee: "Annulée" };
export const TEINTE = { brouillon: "", soumise: "orange", demandee: "orange", validee: "vert", rejetee: "rouge", refusee: "rouge", annulee: "" };

export const nomComplet = (a) => [a.prenom, a.nom].filter(Boolean).join(" ");
export const jours = (j) => `${Number(j).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} j`;
export const moisFr = (m) => new Date(`${m.slice(0, 7)}-01T00:00:00`).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
