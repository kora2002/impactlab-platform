import { useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen } from "lucide-react";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { STATUTS_VERSION } from "./outils";

const RUBRIQUES = [["objet", "Objet"], ["champ", "Champ d'application"], ["regles", "Règles de gestion"], ["acteurs", "Acteurs"], ["documents", "Documents"]];

/**
 * Aide contextuelle (M20-01) : à poser sur n'importe quel écran, par exemple <AideProcedure code="da" />.
 * Le bouton ouvre sur place la version en vigueur de la procédure, ou la version donnée (id) pour un dossier régi par
 * une version antérieure ; rien n'est chargé tant qu'on ne l'ouvre pas.
 */
export default function AideProcedure({ code, version }) {
  const [ouverte, setOuverte] = useState(false);
  if (!code) return null;
  return (
    <div className="no-print">
      <button type="button" aria-expanded={ouverte} onClick={() => setOuverte(!ouverte)}
        style={{ ...s.btnSecondaire, display: "inline-flex", alignItems: "center", gap: "6px" }}>
        <BookOpen size={15} aria-hidden="true" /> {ouverte ? "Masquer la procédure" : "Voir la procédure"}
      </button>
      {ouverte && <Aide code={code} version={version} />}
    </div>
  );
}

function Aide({ code, version }) {
  const aide = useDonnees(version ? `workflows/procedures/${version}/` : `workflows/aide/${code}/`);
  return (
    <Carte style={{ marginTop: "8px", maxWidth: "720px" }}>
      <Etat ressource={aide}>
        {(p) => (
          <>
            <div style={s.titreCarte}>{p.titre}</div>
            <div style={{ ...s.note, marginTop: "-8px", marginBottom: "10px" }}>
              {p.rubrique} · version {p.version} du {dateFr(p.date_effet)}, {STATUTS_VERSION[p.statut][0].toLowerCase()}
            </div>
            <TexteProcedure p={p} />
            <Link to={`/procedures/manuel/${code}${version ? `?version=${version}` : ""}`} style={s.lien}>Ouvrir la fiche et ses versions</Link>
          </>
        )}
      </Etat>
    </Carte>
  );
}

/** Le contenu d'une version : objet, champ d'application, règles, acteurs, documents. */
export function TexteProcedure({ p }) {
  return (
    <div style={{ display: "grid", gap: "10px", marginBottom: "12px", fontSize: "13.5px" }}>
      {RUBRIQUES.map(([cle, libelle]) => (
        <div key={cle}>
          <div style={{ fontWeight: 600 }}>{libelle}</div>
          <div style={{ whiteSpace: "pre-line", color: p[cle] ? "var(--texte)" : "var(--texte-doux)" }}>
            {p[cle] || "À compléter d'après le manuel de procédures."}
          </div>
        </div>
      ))}
    </div>
  );
}
