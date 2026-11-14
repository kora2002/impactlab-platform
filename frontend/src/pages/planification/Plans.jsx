import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/AuthContext";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { s, useDonnees } from "../conductor/outils";
import { ROLES_ECRITURE, STATUTS_PLAN, messageErreur } from "./outils";

const VIDE = { intitule: "", code: "", annee_debut: "", duree: 5 };

// Liste des plans stratégiques (IMPACT'LAB 360, module M05)
export default function Plans() {
  const { utilisateur } = useAuth();
  const peutEcrire = ROLES_ECRITURE.includes(utilisateur?.role);
  const ressource = useDonnees("planification/plans/");
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");

  const creer = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("planification/plans/", form)
      .then(() => { setForm(VIDE); ressource.recharger(); })
      .catch((err) => setErreur(messageErreur(err)));
  };
  const champ = (nom) => ({ value: form[nom], onChange: (e) => setForm({ ...form, [nom]: e.target.value }), required: true });

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Planification stratégique</h1>
          <p style={s.sousTitre}>Plan stratégique, matrice d'actions budgétisée (MAB) et PTBA</p>
        </div>
      </div>

      {peutEcrire && (
        <Carte titre="Nouveau plan stratégique" style={{ marginBottom: "1rem" }}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <form onSubmit={creer} style={{ display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "end", fontSize: "13px", color: "#555" }}>
            <label>Intitulé<br /><input {...champ("intitule")} placeholder="Plan stratégique 2026-2030" style={{ ...s.champ, minWidth: "260px" }} /></label>
            <label>Code<br /><input {...champ("code")} placeholder="PS-2026-2030" style={{ ...s.champ, width: "140px" }} /></label>
            <label>Année de début<br /><input {...champ("annee_debut")} type="number" min="2000" max="2100" style={{ ...s.champ, width: "120px" }} /></label>
            <label>Durée<br />
              <select {...champ("duree")} style={s.champ}>
                {[3, 4, 5].map((duree) => <option key={duree} value={duree}>{duree} ans</option>)}
              </select>
            </label>
            <button type="submit" style={s.btnPrimaire}>Créer le plan</button>
          </form>
        </Carte>
      )}

      <Etat ressource={ressource}>
        {(plans) => (
          <Carte titre={`${plans.length} plan(s)`}>
            {plans.length === 0 ? <div style={s.centre}>Aucun plan stratégique pour l'instant.</div> : (
              <table style={s.table}>
                <thead>
                  <tr>{["Intitulé", "Code", "Période", "Statut"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {plans.map((plan) => (
                    <tr key={plan.id}>
                      <td style={s.td}><Link to={`/planification/${plan.id}`} style={s.lien}>{plan.intitule}</Link></td>
                      <td style={s.td}>{plan.code}</td>
                      <td style={s.td}>{plan.annees[0]} – {plan.annees[plan.annees.length - 1]}</td>
                      <td style={s.td}>
                        <Pastille niveau={plan.statut === "en_execution" ? "vert" : ""}>{STATUTS_PLAN[plan.statut]}</Pastille>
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
