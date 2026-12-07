// Libellés des membres et cotisations (IMPACT'LAB 360, M12) ; les codes sont ceux de l'API.
export const ROLES_PAIEMENT = ["direction", "finances"];

export const TYPES = { physique: "Personne physique", morale: "Personne morale" };
export const CATEGORIES = { fondateur: "Fondateur", adherent: "Adhérent", honneur: "Membre d'honneur" };
export const STATUTS = {
  demande: "Demande reçue", verifiee: "Demande vérifiée", avis_be: "Avis du BE rendu", agreee: "Agréée", refusee: "Refusée",
  actif: "Actif", demission: "Démission", deces: "Décès", radiation: "Radiation",
};
export const TEINTE_STATUT = {
  demande: "orange", verifiee: "orange", avis_be: "orange", agreee: "orange", refusee: "", actif: "vert", demission: "", deces: "", radiation: "rouge",
};
// Étapes du circuit d'admission : [action de l'API, libellé, statut de départ, corps envoyé]
export const ETAPES = [
  ["verifier", "Marquer la demande vérifiée", "demande", {}],
  ["avis-be", "Avis favorable du BE", "verifiee", { avis: "favorable" }],
  ["avis-be", "Avis défavorable du BE", "verifiee", { avis: "defavorable" }],
  ["agreer", "Agréer", "avis_be", {}],
  ["activer", "Activer le membre", "agreee", {}],
];
export const FINS = { demission: "Démission", deces: "Décès" }; // la radiation passe par une sanction prononcée par l'AG
export const NATURES = { adhesion: "Droit d'adhésion", cotisation: "Cotisation annuelle" };
export const MODES = { especes: "Espèces", mobile_money: "Mobile Money", virement: "Virement", cheque: "Chèque", carte: "Carte" };
export const TYPES_SANCTION = { avertissement: "Avertissement (CA)", blame: "Blâme (CA)", suspension: "Suspension (CA)", radiation: "Radiation (AG)" };
export const STATUTS_SANCTION = { instruction: "En instruction", prononcee: "Prononcée", classee: "Classée sans suite" };

export const nomComplet = (m) => [m.prenom, m.nom].filter(Boolean).join(" ");
