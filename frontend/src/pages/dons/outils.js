// Libellés des dons et donateurs (IMPACT'LAB 360, M13) ; les codes sont ceux de l'API.
export const TYPES = { particulier: "Particulier", entreprise: "Entreprise", fondation: "Fondation", diaspora: "Diaspora" };
export const CANAUX = { courriel: "Courriel", sms: "SMS", whatsapp: "WhatsApp", telephone: "Téléphone", courrier: "Courrier" };
export const FORMES = { financier: "Don financier", nature: "Don en nature" };
export const MODES = { especes: "Espèces", mobile_money: "Mobile Money", virement: "Virement", cheque: "Chèque", carte: "Carte" };
export const TYPES_NATURE = { bien: "Bien", service: "Service", competences: "Mécénat de compétences" };
export const STATUTS = { a_verifier: "À vérifier", valide: "Validé", refuse: "Refusé" };
export const TEINTE_STATUT = { a_verifier: "orange", valide: "vert", refuse: "rouge" };
export const ETATS_RECETTE = { attendue: "Attendue", partielle: "Partiellement encaissée", encaissee: "Encaissée", en_retard: "Non encaissée" };

export const nomComplet = (d) => [d.prenom, d.nom].filter(Boolean).join(" ");
export const nature = (don) => (don.forme === "nature" ? `${FORMES.nature} (${TYPES_NATURE[don.type_nature]?.toLowerCase()})` : FORMES.financier);
export const ORGANISATION = "IMPACT'LAB";
