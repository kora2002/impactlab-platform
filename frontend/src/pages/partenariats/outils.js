// Libellés, droits et règles d'affichage des partenariats et conventions (IMPACT'LAB 360, M31) ; les codes sont ceux de l'API.
export const ROLES_SAISIE = ["direction", "responsable"];
export const ROLES_FINANCES = ["direction", "finances"];

export const CATEGORIES = {
  financier: "Financier", technique: "Technique", institutionnel: "Institutionnel", public: "Public",
  academique: "Académique", prive: "Privé", associatif: "Associatif", media: "Média",
};
export const ETAPES = {
  identification: "Identification", diligence: "Diligence raisonnable", capacites: "Évaluation des capacités", formalisation: "Formalisation",
  mise_en_oeuvre: "Mise en œuvre", evaluation: "Évaluation et renouvellement", cloture: "Clôturé",
};
export const NIVEAU_ETAPE = { formalisation: "orange", mise_en_oeuvre: "vert", evaluation: "orange", cloture: "" };
export const RESULTATS = { conforme: "Conforme", reserve: "Réserve", non_conforme: "Non conforme" };
export const NIVEAU_RESULTAT = { conforme: "vert", reserve: "orange", non_conforme: "rouge" };
export const RISQUES = { faible: ["Risque faible", "vert"], modere: ["Risque modéré", "orange"], eleve: ["Risque élevé", "rouge"] };
export const SANTE = { bon: "vert", a_surveiller: "orange", critique: "rouge" };
export const TYPES_INTERACTION = { echange: "Échange", reunion: "Réunion", engagement: "Engagement", autre: "Autre" };
export const TYPES_CONVENTION = {
  protocole: "Protocole d'accord", partenariat: "Convention de partenariat", consortium: "Accord de consortium", sous_subvention: "Convention de sous-subvention",
};
export const STATUTS = { brouillon: "Brouillon", raf: "Chez le RAF", de: "Chez la DE", pca: "Deuxième signature (PCA)", signee: "Signée", resiliee: "Résiliée" };
export const NIVEAU_STATUT = { brouillon: "", raf: "orange", de: "orange", pca: "orange", signee: "vert", resiliee: "rouge" };
export const TYPES_OBLIGATION = {
  rapport_narratif: "Rapport narratif", rapport_financier: "Rapport financier", audit: "Audit", visibilite: "Visibilité", autre: "Autre",
};
export const QUADRANTS = ["Gérer étroitement", "Satisfaire", "Tenir informé", "Surveiller"];

