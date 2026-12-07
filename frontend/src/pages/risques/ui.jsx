import { Pastille } from "../conductor/ui";
import { s } from "../conductor/outils";
import { NIVEAUX, TEINTE_NIVEAU } from "./outils";

/** Cotation « 16 · Élevé » en pastille de la teinte de son niveau ; tiret si le risque n'est pas coté. */
export function Cote({ cotation }) {
  if (!cotation) return <span style={{ color: "#71717A" }}>Non coté</span>;
  return <Pastille niveau={TEINTE_NIVEAU[cotation.niveau]}>{cotation.score} · {NIVEAUX[cotation.niveau]}</Pastille>;
}

/** Zone de texte enregistrée quand on la quitte, si elle a changé. En lecture seule : le texte. */
export function Texte({ valeur, onSauve, libelle, peutEcrire, lignes = 3 }) {
  const initiale = valeur || "";
  if (!peutEcrire) return <div style={{ whiteSpace: "pre-wrap", fontSize: "13px" }}>{initiale || "—"}</div>;
  return (
    <textarea defaultValue={initiale} aria-label={libelle} rows={lignes}
      style={{ ...s.champ, width: "100%", fontFamily: "inherit", resize: "vertical" }}
      onBlur={(e) => { if (e.target.value !== initiale) onSauve(e.target.value); }} />
  );
}

/** Rubrique d'une fiche : libellé au-dessus de son contenu. */
export function Rubrique({ libelle, children }) {
  return (
    <div style={{ marginBottom: "12px" }}>
      <div style={{ fontSize: "12px", fontWeight: "600", color: "#71717A", marginBottom: "4px" }}>{libelle}</div>
      {children}
    </div>
  );
}
