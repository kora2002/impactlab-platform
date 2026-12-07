import { useCallback, useEffect, useState } from "react";
import api from "../../services/api";

// Couleurs de l'annexe D du cahier des charges : trois teintes, toujours avec le même sens.
export const TEINTES = {
  vert:   { background: "#E3F1E6", color: "#1E6B34" },
  orange: { background: "#FDF0DC", color: "#8A5300" },
  rouge:  { background: "#FBE3E1", color: "#A3261B" },
  "":     { background: "#F4F4F5", color: "#3F3F46" },
};
export const BLEU_BANDEAU = "#1F75BE";
export const BLEU_BARRE = "#1F75BE";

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
          ? "Cette page n'est pas ouverte à votre profil. Si vous en avez besoin, parlez-en à la direction."
          : err.response?.status === 404
            ? "Cette fiche est introuvable. Elle a peut-être été supprimée."
            : "Le chargement n'a pas abouti. Vérifiez votre connexion, puis réessayez.";
        setEtat({ requete, data: null, erreur });
      });
    return () => { actif = false; };
  }, [requete, version]);

  // Identité stable : un effet peut dépendre de recharger sans se relancer à chaque rendu
  const recharger = useCallback(() => setVersion((v) => v + 1), []);

  const chargement = etat.requete !== requete;
  return {
    data: chargement ? null : etat.data,
    erreur: chargement ? "" : etat.erreur,
    chargement,
    recharger,
  };
}

export const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;

/** Enregistre des lignes (la première porte les en-têtes) dans un fichier CSV que le tableur ouvre directement. */
export function exporterCsv(nomFichier, lignes) {
  const csv = lignes.map((ligne) => ligne.map((v) => `"${String(v ?? "").replaceAll('"', '""')}"`).join(";")).join("\n");
  const lien = document.createElement("a");
  // Marque BOM en tête de fichier : sans elle, Excel affiche mal les accents
  lien.href = URL.createObjectURL(new Blob([String.fromCharCode(0xFEFF), csv], { type: "text/csv;charset=utf-8;" }));
  lien.download = nomFichier;
  lien.click();
  URL.revokeObjectURL(lien.href);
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
  entete:        { display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "1.5rem", gap: "1rem", flexWrap: "wrap" },
  // Échelle de l'en-tête, identique à l'accueil : le titre d'écran garde la même voix partout
  titre:         { fontSize: "24px", fontWeight: "600", color: "var(--texte)", lineHeight: 1.25, letterSpacing: "-0.025em" },
  sousTitre:     { fontSize: "14px", color: "var(--texte-doux)", marginTop: "4px" },
  carte:         { background: "var(--surface)", borderRadius: "var(--rayon)", padding: "1.25rem", border: "1px solid var(--bordure)", boxShadow: "var(--ombre)" },
  titreCarte:    { fontWeight: "600", fontSize: "15px", color: "var(--texte)", marginBottom: "0.875rem", letterSpacing: "-0.01em" },
  centre:        { padding: "2rem", textAlign: "center", color: "var(--texte-doux)" },
  erreur:        { ...TEINTES.rouge, padding: "10px 14px", borderRadius: "10px", border: "1px solid #F5C9C5", marginBottom: "1rem", fontSize: "13px" },
  succes:        { ...TEINTES.vert, padding: "10px 14px", borderRadius: "10px", border: "1px solid #C3E2CB", marginBottom: "1rem", fontSize: "13px" },
  avertissement: { ...TEINTES.orange, padding: "10px 14px", borderRadius: "10px", border: "1px solid #F5DDB5", marginBottom: "1rem", fontSize: "13px" },
  table:         { width: "100%", borderCollapse: "collapse" },
  // Tableaux façon shadcn/ui : en-têtes en casse normale, lignes séparées d'un filet léger
  th:            { textAlign: "left", height: "40px", padding: "0 12px", fontSize: "13px", fontWeight: "500", color: "var(--texte-doux)", borderBottom: "1px solid var(--bordure)", whiteSpace: "nowrap" },
  td:            { padding: "10px 12px", fontSize: "13.5px", color: "var(--texte)", borderBottom: "1px solid var(--bordure-legere)", verticalAlign: "middle" },
  lien:          { color: BLEU_BANDEAU, fontWeight: "500", textDecoration: "underline", textDecorationColor: "rgba(31, 117, 190, 0.35)", textUnderlineOffset: "3px" },
  btnPrimaire:   { padding: "8px 14px", background: "var(--bleu)", color: "#fff", borderRadius: "8px", fontWeight: "500", fontSize: "13.5px", lineHeight: "20px", border: "1px solid transparent", boxShadow: "var(--ombre)", cursor: "pointer" },
  btnSecondaire: { padding: "8px 14px", background: "var(--surface)", color: "var(--texte)", borderRadius: "8px", fontWeight: "500", fontSize: "13.5px", lineHeight: "20px", border: "1px solid var(--bordure)", boxShadow: "var(--ombre)", cursor: "pointer" },
  champ:         { padding: "7px 10px", border: "1px solid var(--bordure)", borderRadius: "8px", fontSize: "13.5px", background: "var(--surface)", boxShadow: "var(--ombre)" },
  grille:        (colonnes) => ({ display: "grid", gridTemplateColumns: `repeat(${colonnes}, minmax(0, 1fr))`, gap: "1rem", marginBottom: "1rem" }),
  bandeau:       { background: BLEU_BANDEAU, color: "#fff", borderRadius: "var(--rayon)", padding: "1rem 1.25rem", display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", gap: "1rem", flexWrap: "wrap" },
  note:          { fontSize: "12.5px", color: "var(--texte-doux)" },
  label:         { display: "block", fontSize: "13.5px", fontWeight: "500", color: "var(--texte)", marginBottom: "6px" },
  // Petit bouton d'une ligne de liste (ajouter, supprimer)
  btnAction:     { padding: "4px 9px", background: "var(--surface)", color: "var(--bleu)", borderRadius: "6px", fontWeight: "500", fontSize: "12px", border: "1px solid var(--bordure)", boxShadow: "var(--ombre)", cursor: "pointer" },
};
