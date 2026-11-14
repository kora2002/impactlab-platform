import { useEffect, useState } from "react";
import api from "../../services/api";

// Couleurs de l'annexe D du cahier des charges : trois teintes, toujours avec le même sens.
export const TEINTES = {
  vert:   { background: "#E3F1E6", color: "#1E6B34" },
  orange: { background: "#FDF0DC", color: "#8A5300" },
  rouge:  { background: "#FBE3E1", color: "#A3261B" },
  "":     { background: "#F3F4F6", color: "#444" },
};
export const BLEU_BANDEAU = "#1F3A5F";
export const BLEU_BARRE = "#4A78B5";

export const pct = (v, decimales = 1) =>
  v === null || v === undefined ? "—" : `${(v * 100).toFixed(decimales).replace(".", ",")} %`;
export const dateFr = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "—");
export const ouiNon = (v) => (v === true ? "Oui" : v === false ? "Non" : "—");
export const texte = (v) => (v === null || v === undefined || v === "" ? "—" : v);

export function valeurKpi(k) {
  if (k.valeur === null || k.valeur === undefined) return "—";
  return k.format === "pct" ? pct(k.valeur) : k.valeur;
}

/** Charge une ressource de l'API ; la recharge quand l'adresse ou les paramètres changent. */
export function useDonnees(url, params) {
  const requete = JSON.stringify([url, params || {}]);
  const [etat, setEtat] = useState({ requete: null, data: null, erreur: "" });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let actif = true;
    const [adresse, parametres] = JSON.parse(requete);
    api.get(adresse, { params: parametres })
      .then((res) => { if (actif) setEtat({ requete, data: res.data, erreur: "" }); })
      .catch((err) => {
        if (!actif) return;
        const erreur = err.response?.status === 403
          ? "Accès non autorisé pour votre rôle."
          : err.response?.status === 404 ? "Fiche introuvable." : "Erreur de chargement.";
        setEtat({ requete, data: null, erreur });
      });
    return () => { actif = false; };
  }, [requete, version]);

  const chargement = etat.requete !== requete;
  return {
    data: chargement ? null : etat.data,
    erreur: chargement ? "" : etat.erreur,
    chargement,
    recharger: () => setVersion((v) => v + 1),
  };
}

export function telecharger(url, nomFichier) {
  return api.get(url, { responseType: "blob" }).then((res) => {
    const lien = document.createElement("a");
    lien.href = window.URL.createObjectURL(res.data);
    lien.download = nomFichier;
    lien.click();
    window.URL.revokeObjectURL(lien.href);
  });
}

export const s = {
  entete:        { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", gap: "1rem", flexWrap: "wrap" },
  titre:         { fontSize: "22px", fontWeight: "700", color: "#1a1a1a" },
  sousTitre:     { fontSize: "13px", color: "#666", marginTop: "4px" },
  carte:         { background: "#fff", borderRadius: "12px", padding: "1.25rem", border: "1px solid #f0f0f0", boxShadow: "0 1px 4px rgba(0,0,0,0.04)" },
  titreCarte:    { fontWeight: "600", fontSize: "14px", color: "#1a1a1a", marginBottom: "0.75rem" },
  centre:        { padding: "2rem", textAlign: "center", color: "#666" },
  erreur:        { ...TEINTES.rouge, padding: "10px 14px", borderRadius: "8px", marginBottom: "1rem", fontSize: "13px" },
  succes:        { ...TEINTES.vert, padding: "10px 14px", borderRadius: "8px", marginBottom: "1rem", fontSize: "13px" },
  avertissement: { ...TEINTES.orange, padding: "10px 14px", borderRadius: "8px", marginBottom: "1rem", fontSize: "13px" },
  table:         { width: "100%", borderCollapse: "collapse" },
  th:            { textAlign: "left", padding: "8px 10px", fontSize: "11px", fontWeight: "600", color: "#666", borderBottom: "2px solid #f0f0f0", textTransform: "uppercase", whiteSpace: "nowrap" },
  td:            { padding: "8px 10px", fontSize: "13px", color: "#444", borderBottom: "1px solid #f5f5f5", verticalAlign: "middle" },
  lien:          { color: BLEU_BANDEAU, fontWeight: "600", textDecoration: "underline" },
  // width « auto » : Login.css pose un « button { width: 100% } » global qui s'applique à toute l'application
  btnPrimaire:   { width: "auto", padding: "9px 16px", background: "#042C53", color: "#fff", borderRadius: "8px", fontWeight: "600", fontSize: "13px", border: "none", cursor: "pointer" },
  btnSecondaire: { width: "auto", padding: "8px 14px", background: "#fff", color: "#042C53", borderRadius: "8px", fontWeight: "600", fontSize: "13px", border: "1px solid #d0d7de", cursor: "pointer" },
  champ:         { padding: "8px 10px", border: "1px solid #d0d7de", borderRadius: "8px", fontSize: "13px", background: "#fff" },
  grille:        (colonnes) => ({ display: "grid", gridTemplateColumns: `repeat(${colonnes}, minmax(0, 1fr))`, gap: "1rem", marginBottom: "1rem" }),
  bandeau:       { background: BLEU_BANDEAU, color: "#fff", borderRadius: "12px", padding: "1rem 1.25rem", display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", gap: "1rem", flexWrap: "wrap" },
  note:          { fontSize: "12px", color: "#666" },
};
