import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/AuthContext";
import { Etat } from "../conductor/ui";
import { s, useDonnees } from "../conductor/outils";
import { ROLES_ECRITURE, STATUTS_PLAN, messageErreur } from "./outils";
import Mab from "./Mab";
import Ptba from "./Ptba";

// Page d'un plan stratégique : sa matrice d'actions budgétisée et ses PTBA annuels.
export default function Plan() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const peutEcrire = ROLES_ECRITURE.includes(utilisateur?.role);
  const ressource = useDonnees(`planification/plans/${id}/`);
  const [onglet, setOnglet] = useState("mab");
  const [erreur, setErreur] = useState("");

  const changerStatut = (statut) => {
    setErreur("");
    api.patch(`planification/plans/${id}/`, { statut })
      .then(ressource.recharger)
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <Etat ressource={ressource}>
      {(plan) => (
        <div>
          <div style={{ marginBottom: "10px" }}><Link to="/planification" style={s.lien}>← Plans stratégiques</Link></div>
          <div style={s.bandeau}>
            <div>
              <div style={{ fontWeight: "700", fontSize: "16px" }}>{plan.intitule}</div>
              <div style={{ fontSize: "12px", opacity: 0.85 }}>
                {plan.code} · {plan.annees[0]} – {plan.annees[plan.annees.length - 1]} ({plan.duree} ans)
              </div>
            </div>
            <label style={{ fontSize: "13px" }}>
              Statut{" "}
              <select value={plan.statut} disabled={!peutEcrire} onChange={(e) => changerStatut(e.target.value)} style={s.champ}>
                {Object.entries(STATUTS_PLAN).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
              </select>
            </label>
          </div>
          {erreur && <div style={s.erreur}>{erreur}</div>}

          <div style={{ display: "flex", gap: "8px", marginBottom: "1rem" }}>
            {[["mab", "Matrice d'actions budgétisée"], ["ptba", "PTBA annuel"]].map(([code, libelle]) => (
              <button key={code} onClick={() => setOnglet(code)} aria-pressed={onglet === code}
                style={onglet === code ? s.btnPrimaire : s.btnSecondaire}>{libelle}</button>
            ))}
          </div>

          {onglet === "mab"
            ? <Mab planId={plan.id} peutEcrire={peutEcrire} />
            : <Ptba plan={plan} peutEcrire={peutEcrire} />}
        </div>
      )}
    </Etat>
  );
}
