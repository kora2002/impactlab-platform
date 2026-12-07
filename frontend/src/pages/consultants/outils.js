// Libellés et droits des consultants et intervenants (IMPACT'LAB 360, M16) ; les codes sont ceux de l'API.
export const ROLES_SUIVI = ["direction", "responsable"];
export const ROLES_FINANCES = ["direction", "finances"];
export const STATUTS_INTERVENANT = { consultant: "Consultant", formateur: "Formateur", coach: "Coach", mentor: "Mentor bénévole" };
export const STATUTS_MISSION = { preparation: "En préparation", en_cours: "En cours", terminee: "Terminée", annulee: "Annulée" };
export const NIVEAU_MISSION = { preparation: "", en_cours: "orange", terminee: "vert", annulee: "" };
export const STATUTS_LIVRABLE = { attendu: "Attendu", remis: "Remis", valide: "Validé", rejete: "Rejeté" };
export const NIVEAU_LIVRABLE = { attendu: "", remis: "orange", valide: "vert", rejete: "rouge" };
// Réquisitions auxquelles un livrable validé peut être rattaché : toutes sauf brouillon et rejetée
export const STATUTS_REQUISITION_PAYABLE = "soumise,verifiee,offre_retenue,approuvee,commandee,receptionnee,facturee,payee";

export const note = (n) => (n ? `${String(n).replace(".", ",")} / 5` : "—");

// Corps multipart pour les envois avec fichier ; les champs vides partent tels quels
export const formulaire = (champs) => {
  const corps = new FormData();
  Object.entries(champs).forEach(([cle, valeur]) => { if (valeur !== null && valeur !== undefined) corps.append(cle, valeur); });
  return corps;
};
