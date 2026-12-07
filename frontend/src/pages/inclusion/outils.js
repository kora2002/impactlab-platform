// Libellés de genre et inclusion (IMPACT'LAB 360, M27) ; les codes sont ceux de l'API.
export const ROLES_SUIVI = ["direction", "merl", "responsable"];
export const ROLES_PROFILS = ["direction", "merl"]; // données sensibles

// Questions courtes du Washington Group, dans l'ordre du questionnaire
export const DOMAINES = [
  ["vue", "Voir, même avec des lunettes"],
  ["ouie", "Entendre, même avec un appareil auditif"],
  ["mobilite", "Marcher ou monter des marches"],
  ["cognition", "Se souvenir ou se concentrer"],
  ["soins", "Prendre soin de soi (se laver, s'habiller)"],
  ["communication", "Communiquer dans sa langue habituelle"],
];
export const REPONSES_WG = [
  [1, "Aucune difficulté"], [2, "Quelques difficultés"], [3, "Beaucoup de difficultés"], [4, "Ne peut pas du tout"],
];

export const INDICATEURS = [
  ["femmes", "part_femmes", "Femmes"], ["handicap", "part_handicap", "Personnes handicapées"],
  ["vulnerables", "part_vulnerables", "Personnes vulnérables"], ["jeunes", "part_jeunes", "Jeunes (35 ans au plus)"],
];
export const TRANCHES = [["moins_18", "Moins de 18 ans"], ["18_24", "18 à 24 ans"], ["25_35", "25 à 35 ans"], ["plus_35", "Plus de 35 ans"], ["inconnu", "Âge inconnu"]];

export const ouiNonInconnu = (v) => (v === true ? "Oui" : v === false ? "Non" : "Non renseigné");
