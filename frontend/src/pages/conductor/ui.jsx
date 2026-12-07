import { Link } from "react-router-dom";
import { BLEU_BARRE, TEINTES, pct, s, texte } from "./outils";

const NIVEAU_STATUT = { "Terminé": "vert", "En cours": "orange", "Non démarré": "rouge", "Abandon": "" };

export function Pastille({ niveau = "", children }) {
  return (
    <span style={{ ...TEINTES[niveau] || TEINTES[""], display: "inline-flex", alignItems: "center", padding: "2px 8px", borderRadius: "6px", fontSize: "11.5px", fontWeight: "600", lineHeight: "18px", whiteSpace: "nowrap" }}>
      {children}
    </span>
  );
}

export function Carte({ titre, children, style }) {
  return (
    <div style={{ ...s.carte, ...style }}>
      {titre && <div style={s.titreCarte}>{titre}</div>}
      {children}
    </div>
  );
}

/** Attend la ressource de useDonnees, puis appelle children(data). */
export function Etat({ ressource, children }) {
  // Une silhouette qui miroite annonce le contenu ; une erreur propose toujours de réessayer
  if (ressource.chargement) return <div className="squelette" style={{ height: "160px" }} role="status" aria-label="Chargement en cours" />;
  if (ressource.erreur) {
    return (
      <div style={{ ...s.erreur, display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", flexWrap: "wrap" }} role="alert">
        <span>{ressource.erreur}</span>
        <button className="no-print" style={{ ...s.btnSecondaire, padding: "5px 12px" }} onClick={ressource.recharger}>Réessayer</button>
      </div>
    );
  }
  return children(ressource.data);
}

/** Barre de 0 à 1, avec un repère vertical facultatif (par exemple le seuil de 70 %). */
export function Barre({ taux, repere, couleur = BLEU_BARRE, hauteur = 10 }) {
  const largeur = Math.max(0, Math.min(1, taux || 0)) * 100;
  return (
    <div style={{ position: "relative", background: "var(--muted)", borderRadius: "999px", height: hauteur, minWidth: "60px" }}>
      <div style={{ width: `${largeur}%`, background: couleur, height: "100%", borderRadius: "999px" }} />
      {repere !== undefined && (
        <div style={{ position: "absolute", left: `${repere * 100}%`, top: -3, bottom: -3, width: "2px", background: "#A3261B" }} />
      )}
    </div>
  );
}

/** Barre empilée à 100 %. segments : [{ libelle, valeur, couleur }]. La légende porte les chiffres. */
export function BarreEmpilee({ segments }) {
  const total = segments.reduce((somme, segment) => somme + segment.valeur, 0);
  if (!total) return <div style={s.note}>Pas encore de données à afficher.</div>;
  return (
    <div>
      <div style={{ display: "flex", height: "14px", borderRadius: "999px", overflow: "hidden", gap: "2px" }}>
        {segments.filter((segment) => segment.valeur > 0).map((segment) => (
          <div key={segment.libelle} style={{ width: `${(segment.valeur / total) * 100}%`, background: segment.couleur }} />
        ))}
      </div>
      <div style={{ display: "flex", gap: "14px", flexWrap: "wrap", marginTop: "8px", fontSize: "12px", color: "var(--texte-doux)" }}>
        {segments.map((segment) => (
          <span key={segment.libelle}>
            <span style={{ display: "inline-block", width: 10, height: 10, borderRadius: 2, background: segment.couleur, marginRight: 5 }} />
            {segment.libelle} : <strong>{segment.valeur}</strong>
          </span>
        ))}
      </div>
    </div>
  );
}

/** Ligne « libellé : valeur » des fiches. */
export function Ligne({ libelle, children }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", gap: "12px", padding: "7px 0", borderBottom: "1px solid var(--bordure-legere)", fontSize: "13.5px" }}>
      <span style={{ color: "var(--texte-doux)" }}>{libelle}</span>
      <span style={{ fontWeight: "500", color: "var(--texte)", textAlign: "right", minWidth: 0, overflowWrap: "anywhere" }}>{children}</span>
    </div>
  );
}

/** Barre de présence avec le repère du seuil et la valeur en clair. */
export function Presence({ taux, seuil = 0.7 }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: "140px" }}>
      <div style={{ flex: 1 }}><Barre taux={taux} repere={seuil} /></div>
      <span style={{ width: "48px", textAlign: "right" }}>{pct(taux, 0)}</span>
    </div>
  );
}

export function TableJP({ jps, avecJL = false }) {
  if (!jps.length) return <div style={s.centre}>Aucun Jeune Pair à afficher pour l'instant.</div>;
  const colonnes = ["Nom", "Genre", "Âge", "Cohorte", ...(avecJL ? ["Classe", "Jeune Leader"] : []), "Présence", "Statut", "Alerte"];
  return (
    <table style={s.table}>
      <thead>
        <tr>{colonnes.map((colonne) => <th key={colonne} style={s.th}>{colonne}</th>)}</tr>
      </thead>
      <tbody>
        {jps.map((jp) => (
          <tr key={jp.id} style={jp.doublon ? { background: "var(--muted)" } : undefined}>
            <td style={s.td}><Link to={`/conductor/jp/${jp.id}`} style={s.lien}>{jp.nom}</Link></td>
            <td style={s.td}>{texte(jp.genre)}</td>
            <td style={s.td}>{texte(jp.age)}</td>
            <td style={s.td}>{texte(jp.cohorte)}</td>
            {avecJL && <td style={s.td}>{texte(jp.classe)}</td>}
            {avecJL && (
              <td style={s.td}>
                {jp.jl_id
                  ? <Link to={`/conductor/jl/${jp.jl_id}`} style={s.lien}>{jp.jeune_leader}</Link>
                  : texte(jp.jeune_leader)}
              </td>
            )}
            <td style={s.td}><Presence taux={jp.pct_presence} /></td>
            <td style={s.td}><Pastille niveau={NIVEAU_STATUT[jp.statut]}>{jp.statut}</Pastille></td>
            <td style={{ ...s.td, color: TEINTES.rouge.color, fontWeight: "700" }}>
              {[jp.alerte, jp.doublon ? "Doublon potentiel" : ""].filter(Boolean).join(" · ")}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
