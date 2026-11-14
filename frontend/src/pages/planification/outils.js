// Montants en FCFA : sans décimales, milliers séparés par une espace (cahier des charges IL360, §12.6)
export const fcfa = (n) => (n === null || n === undefined ? "—" : Math.round(n).toLocaleString("fr-FR"));

export const ROLES_ECRITURE = ["direction", "responsable", "finances"];

export const STATUTS_PLAN = {
  brouillon: "Brouillon", consultation: "Consultation interne", valide_ca: "Validé par le CA",
  adopte_ag: "Adopté par l'AG", en_execution: "En exécution", revise: "Révisé à mi-parcours", cloture: "Clôturé",
};
export const STATUTS_PTBA = {
  preparation: "En préparation", arbitrage: "En arbitrage", valide_de: "Validé par la Direction Exécutive",
  vote_ca: "Voté par le CA", adopte: "Présenté à l'AG",
};

/** Message lisible à partir d'une erreur de l'API (DRF renvoie { champ: [messages] } ou { detail }). */
export function messageErreur(err) {
  const data = err.response?.data;
  if (!data) return "Serveur injoignable.";
  if (err.response.status === 403) return "Action non autorisée pour votre rôle.";
  if (typeof data !== "object") return "Erreur du serveur.";
  return Object.values(data).flat().join(" ");
}

// Petit bouton d'action dans une ligne de tableau (width auto : voir le « button » global de Login.css)
export const btnLigne = {
  width: "auto", padding: "2px 7px", marginLeft: "4px", background: "#fff", color: "#042C53",
  border: "1px solid #d0d7de", borderRadius: "6px", fontSize: "11px", fontWeight: "600", cursor: "pointer",
};
