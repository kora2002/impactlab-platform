import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { STATUTS_ACTION } from "./outils";

// Suivi des décisions (M03-05) : toutes les actions nées des résolutions, tous organes confondus.
export default function Decisions() {
  const [ouvertes, setOuvertes] = useState(true);
  const ressource = useDonnees("gouvernance/actions/", ouvertes ? { ouvertes: 1 } : {});
  const [erreur, setErreur] = useState("");

  const changerStatut = (action, statut) => {
    setErreur("");
    api.patch(`gouvernance/actions/${action.id}/`, { statut })
      .then(ressource.recharger)
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <div>
      <label style={{ display: "block", marginBottom: "1rem", fontSize: "13px", color: "#71717A" }}>
        <input type="checkbox" checked={ouvertes} onChange={(e) => setOuvertes(e.target.checked)} />{" "}
        Seulement les actions ouvertes
      </label>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(actions) => (
          <Carte titre={`${actions.length} action(s) de suivi`}>
            {actions.length === 0 ? <div style={s.centre}>Aucune action de suivi.</div> : (
              <table style={s.table}>
                <thead>
                  <tr>{["Résolution", "Action", "Responsable", "Échéance", "Statut"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {actions.map((action) => (
                    <tr key={action.id}>
                      <td style={s.td}>
                        <Link to={`/gouvernance/reunions/${action.reunion}`} style={s.lien}>{action.numero}</Link>
                        <div style={s.note}>{action.decision}</div>
                      </td>
                      <td style={s.td}>{action.libelle}</td>
                      <td style={s.td}>{texte(action.responsable)}</td>
                      <td style={s.td}>
                        {action.en_retard
                          ? <Pastille niveau="rouge">En retard · {dateFr(action.echeance)}</Pastille>
                          : dateFr(action.echeance)}
                      </td>
                      <td style={s.td}>
                        <select value={action.statut} aria-label={`Statut de l'action ${action.libelle}`}
                          onChange={(e) => changerStatut(action, e.target.value)} style={{ ...s.champ, padding: "4px 6px" }}>
                          {Object.entries(STATUTS_ACTION).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Carte>
        )}
      </Etat>
    </div>
  );
}
