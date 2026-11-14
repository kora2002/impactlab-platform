import { useState } from "react";
import { Link } from "react-router-dom";
import { Carte, Etat, Pastille, Presence } from "./ui";
import { pct, s, texte, useDonnees } from "./outils";

const COLONNES = [
  ["rang", "Rang"], ["nom", "Jeune Leader"], ["statut", "Statut"], ["inscrits", "JP inscrits"],
  ["termines", "Terminés"], ["en_cours", "En cours"], ["non_demarres", "Non démarrés"], ["abandons", "Abandons"],
  ["taux_achevement", "Achèvement"], ["presence_moyenne", "Présence moy."], ["formation", "Formation"],
  ["anomalies", "Anomalies"], ["jours_inactif", "Jours sans utilisation"],
];

export default function ClassementJL({ round }) {
  const ressource = useDonnees("conductor/jl/", { round });
  return <Etat ressource={ressource}>{(lignes) => <Tableau lignes={lignes} />}</Etat>;
}

function Tableau({ lignes }) {
  const [tri, setTri] = useState({ champ: "rang", sens: 1 });
  if (!lignes.length) return <div style={s.centre}>Aucun Jeune Leader importé pour ce Round.</div>;

  // les valeurs vides restent toujours en bas, quel que soit le sens du tri
  const triees = [...lignes].sort((a, b) => {
    const [x, y] = [a[tri.champ], b[tri.champ]];
    if (x === null || x === undefined) return 1;
    if (y === null || y === undefined) return -1;
    return (typeof x === "string" ? x.localeCompare(y, "fr") : x - y) * tri.sens;
  });
  const trier = (champ) => setTri({ champ, sens: tri.champ === champ ? -tri.sens : 1 });

  return (
    <Carte titre={`${lignes.length} Jeunes Leaders — cliquez sur un en-tête pour trier`}>
      <div style={{ overflowX: "auto" }}>
        <table style={s.table}>
          <thead>
            <tr>
              {COLONNES.map(([champ, libelle]) => (
                <th key={champ} style={s.th}
                  aria-sort={tri.champ === champ ? (tri.sens === 1 ? "ascending" : "descending") : "none"}>
                  <button onClick={() => trier(champ)} style={styles.btnTri}>
                    {libelle}{tri.champ === champ ? (tri.sens === 1 ? " ▲" : " ▼") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {triees.map((jl) => (
              <tr key={jl.id}>
                <td style={s.td}>{texte(jl.rang)}</td>
                <td style={s.td}><Link to={`/conductor/jl/${jl.id}`} style={s.lien}>{jl.nom}</Link></td>
                <td style={s.td}>{texte(jl.statut)}</td>
                <td style={s.td}>{jl.inscrits}</td>
                <td style={s.td}>{jl.termines}</td>
                <td style={s.td}>{jl.en_cours}</td>
                <td style={s.td}>{jl.non_demarres}</td>
                <td style={s.td}>{jl.abandons}</td>
                <td style={{ ...s.td, fontWeight: "600" }}>{pct(jl.taux_achevement)}</td>
                <td style={s.td}><Presence taux={jl.presence_moyenne} /></td>
                <td style={s.td}>
                  {jl.modules_total ? `${jl.modules_faits ?? 0} / ${jl.modules_total}` : "—"}
                </td>
                <td style={s.td}>
                  {jl.anomalies > 0
                    ? <Pastille niveau={jl.anomalies > 5 ? "rouge" : "orange"}>{jl.anomalies}</Pastille>
                    : 0}
                </td>
                <td style={s.td}>
                  {jl.jours_inactif === null ? "—" : (
                    <Pastille niveau={jl.inactif ? "rouge" : jl.jours_inactif > 14 ? "orange" : "vert"}>
                      {jl.jours_inactif}
                    </Pastille>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Carte>
  );
}

const styles = {
  btnTri: { width: "auto", background: "none", border: "none", borderRadius: 0, cursor: "pointer", font: "inherit", color: "inherit", textTransform: "inherit", padding: 0 },
};
