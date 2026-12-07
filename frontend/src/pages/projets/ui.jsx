import { Barre } from "../conductor/ui";
import { s, texte } from "../conductor/outils";
import { pourcent } from "./outils";

/** Liste déroulante enregistrée dès qu'on change. options : [[valeur, libellé]]. En lecture seule : le libellé. */
export function Choix({ valeur, options, onChange, libelle, peutEcrire = true, vide }) {
  const actuelle = valeur ?? "";
  if (!peutEcrire) return <span>{texte(options.find(([code]) => String(code) === String(actuelle))?.[1])}</span>;
  return (
    <select value={actuelle} aria-label={libelle} onChange={(e) => onChange(e.target.value)}
      style={{ ...s.champ, padding: "4px 6px", fontSize: "12.5px", maxWidth: "200px", boxShadow: "none" }}>
      {vide !== undefined && <option value="">{vide}</option>}
      {options.map(([code, nom]) => <option key={code} value={code}>{nom}</option>)}
    </select>
  );
}

/** Chiffre clé dans sa carte. */
export function Chiffre({ libelle, children, note }) {
  return (
    <div style={s.carte}>
      <div style={{ fontSize: "13px", fontWeight: "500", color: "var(--texte-doux)" }}>{libelle}</div>
      <div style={{ fontSize: "24px", fontWeight: "600", letterSpacing: "-0.025em", color: "var(--texte)", margin: "6px 0 2px", fontVariantNumeric: "tabular-nums", lineHeight: 1.2 }}>{children}</div>
      {note && <div style={s.note}>{note}</div>}
    </div>
  );
}

/** Barre d'avancement de 0 à 100, avec la valeur en clair. */
export function Avancement({ valeur }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: "130px" }}>
      <div style={{ flex: 1 }}><Barre taux={(valeur || 0) / 100} /></div>
      <span style={{ width: "44px", textAlign: "right" }}>{pourcent(valeur)}</span>
    </div>
  );
}

/** Tableau en lecture seule. lignes : [[cellule, …]] ; vide : le message quand il n'y a aucune ligne. */
export function Tableau({ colonnes, lignes, vide }) {
  if (!lignes.length) return <div style={s.note}>{vide}</div>;
  return (
    <div style={{ overflowX: "auto" }}>
      <table style={s.table}>
        <thead>
          <tr>{colonnes.map((colonne) => <th key={colonne} style={s.th}>{colonne}</th>)}</tr>
        </thead>
        <tbody>
          {lignes.map((cellules, i) => (
            <tr key={i}>{cellules.map((cellule, j) => <td key={j} style={s.td}>{cellule}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
