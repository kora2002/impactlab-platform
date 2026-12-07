// Libellés du suivi-évaluation (IMPACT'LAB 360, M25) ; les codes sont ceux de l'API.
export const ROLES_ECRITURE_SE = ["direction", "merl", "responsable"];

export const STATUTS_PLAN = {
  brouillon: "Brouillon", soumis: "Soumis pour validation", valide_se: "Validé par le suivi-évaluation", valide_de: "Validé par la Direction",
};
export const TEINTE_PLAN = { brouillon: "", soumis: "orange", valide_se: "orange", valide_de: "vert" };
// Étapes du circuit du plan : [action de l'API, libellé du bouton, statuts de départ, rôles autorisés]
export const ETAPES_PLAN = [
  ["soumettre", "Soumettre pour validation", ["brouillon"], ["direction", "merl", "responsable"]],
  ["valider-se", "Valider (suivi-évaluation)", ["soumis"], ["direction", "merl"]],
  ["valider-de", "Valider (Direction)", ["valide_se"], ["direction"]],
  ["renvoyer", "Renvoyer en brouillon", ["soumis", "valide_se", "valide_de"], ["direction", "merl"]],
];

export const METHODES = {
  enquete: "Enquête", registre: "Registre ou liste de présence", observation: "Observation",
  entretien: "Entretiens ou groupes de discussion", documents: "Revue documentaire", autre: "Autre",
};
export const FREQUENCES = {
  mensuelle: "Mensuelle", trimestrielle: "Trimestrielle", semestrielle: "Semestrielle", annuelle: "Annuelle", ponctuelle: "Ponctuelle",
};
export const ETATS_ECHEANCE = { a_venir: "À venir", proche: "Proche", en_retard: "En retard", realisee: "Réalisée" };
export const TEINTE_ETAT = { a_venir: "", proche: "orange", en_retard: "rouge", realisee: "vert" };

export const TYPES_EVALUATION = { mi_parcours: "Mi-parcours", finale: "Finale", thematique: "Thématique", autre: "Autre" };
export const MODES = { interne: "Interne", externe: "Externe" };
export const STATUTS_EVALUATION = { preparation: "En préparation", en_cours: "En cours", rapport_remis: "Rapport remis", cloturee: "Clôturée" };
export const CRITERES = [
  ["pertinence", "Pertinence"], ["coherence", "Cohérence"], ["efficacite", "Efficacité"],
  ["efficience", "Efficience"], ["impact", "Impact"], ["durabilite", "Durabilité"],
];
export const NOTES = [[1, "1 · Insatisfaisant"], [2, "2 · Peu satisfaisant"], [3, "3 · Satisfaisant"], [4, "4 · Très satisfaisant"]];
export const REPONSES = { en_attente: "En attente", acceptee: "Acceptée", partielle: "Partiellement acceptée", rejetee: "Rejetée" };
export const STATUTS_ACTION = { a_lancer: "À lancer", en_cours: "En cours", realisee: "Réalisée", abandonnee: "Abandonnée" };

export const CANAUX = {
  formulaire: "Formulaire", telephone: "Téléphone", whatsapp: "WhatsApp", boite: "Boîte à suggestions", rencontre: "Rencontre", autre: "Autre",
};
export const TYPES_RETOUR = { plainte: "Plainte", suggestion: "Suggestion", question: "Question", felicitation: "Félicitation" };
export const STATUTS_RETOUR = { recu: "Reçu", en_traitement: "En traitement", repondu: "Répondu", clos: "Clos" };

export const note = (n) => (n === null || n === undefined ? "—" : `${n.toFixed(1).replace(".", ",")} / 4`);
