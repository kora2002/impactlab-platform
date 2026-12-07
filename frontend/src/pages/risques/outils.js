// Libellés de la gestion des risques (IMPACT'LAB 360, M28) ; les codes sont ceux de l'API.
export const NIVEAUX = { faible: "Faible", modere: "Modéré", eleve: "Élevé", critique: "Critique" };
// L'échelle du CDC en quatre crans : teinte des pastilles, puis fond des cases de la carte 5 × 5
export const TEINTE_NIVEAU = { faible: "vert", modere: "", eleve: "orange", critique: "rouge" };
export const FOND_NIVEAU = { faible: "#CFE8D4", modere: "#F5E6AE", eleve: "#F6C48C", critique: "#EE9C92" };

export const NIVEAUX_REGISTRE = { organisation: "Organisation", programme: "Programme", projet: "Projet", partenaire: "Partenaire" };
export const OBJET_DU_NIVEAU = { programme: "programme", projet: "projet", partenaire: "bailleur" };
export const STRATEGIES = { eviter: "Éviter", reduire: "Réduire", transferer: "Transférer ou partager", accepter: "Accepter" };
export const EFFICACITES = { efficace: "Efficaces", partielle: "Partiellement efficaces", insuffisante: "Insuffisants" };
export const STATUTS_RISQUE = { actif: "Actif", clos: "Clos" };
export const STATUTS_ACTION = { a_faire: "À faire", en_cours: "En cours", faite: "Faite", abandonnee: "Abandonnée" };
export const TYPES_INCIDENT = { perte: "Perte", fraude: "Fraude", securite: "Sécurité", donnees: "Données", protection: "Protection", autre: "Autre" };
export const STATUTS_INCIDENT = { declare: "Déclaré", analyse: "Analysé", clos: "Clos" };
export const SOURCES = { commissaire: "Commissaire aux comptes", bailleur: "Audit d'un bailleur", controle_interne: "Contrôle interne", autre: "Autre" };
export const STATUTS_RECO = { a_lancer: "À lancer", en_cours: "En cours", mise_en_oeuvre: "Mise en œuvre", abandonnee: "Abandonnée" };
export const TENDANCES = { hausse: "En hausse", baisse: "En baisse", stable: "Stable" };
export const MOUVEMENTS = { hausse: "En hausse", baisse: "En baisse", nouveau: "Nouvellement coté", sorti: "Plus coté" };

export const COTES = [1, 2, 3, 4, 5].map((n) => [n, String(n)]);
export const ROUGE_RETARD = "#A3261B";

/** [[code, libellé]] pour les listes déroulantes. */
export const options = (libelles) => Object.entries(libelles);

/** Objet concerné par un risque, tel qu'on le lit dans le registre. */
export function objetDuRisque(risque) {
  if (risque.niveau === "projet") return risque.projet_code || "Projet";
  if (risque.niveau === "programme") return risque.programme_nom || "Programme";
  if (risque.niveau === "partenaire") return risque.bailleur_nom || "Partenaire";
  return "Organisation";
}
