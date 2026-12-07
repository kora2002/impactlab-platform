import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { STATUTS_REUNION, TYPES_REUNION } from "./outils";

// Réunions statutaires (M02) : liste et planification. La séance elle-même est dans Reunion.jsx.
export default function Reunions() {
  const navigate = useNavigate();
  const organes = useDonnees("gouvernance/organes/");
  const reunions = useDonnees("gouvernance/reunions/");
  const [form, setForm] = useState({ organe: "", type: "ordinaire", date: "", lieu: "" });
  const [erreur, setErreur] = useState("");

  const creer = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("gouvernance/reunions/", form)
      .then((res) => navigate(`/gouvernance/reunions/${res.data.id}`))
      .catch((err) => setErreur(messageErreur(err)));
  };
  const champ = (nom) => ({ value: form[nom], onChange: (e) => setForm({ ...form, [nom]: e.target.value }) });

  return (
    <div>
      <Carte titre="Planifier une réunion" style={{ marginBottom: "1rem" }}>
        {erreur && <div style={s.erreur}>{erreur}</div>}
        <form onSubmit={creer} style={{ display: "flex", gap: "14px", flexWrap: "wrap", alignItems: "end", fontSize: "13px", color: "#71717A" }}>
          <label>Organe<br />
            <select required {...champ("organe")} style={s.champ}>
              <option value="">Choisir…</option>
              {(organes.data || []).map((organe) => <option key={organe.id} value={organe.id}>{organe.code} — {organe.nom}</option>)}
            </select>
          </label>
          <label>Type<br />
            <select {...champ("type")} style={s.champ}>
              {Object.entries(TYPES_REUNION).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
            </select>
          </label>
          <label>Date<br /><input required type="date" {...champ("date")} style={s.champ} /></label>
          <label>Lieu<br /><input {...champ("lieu")} placeholder="Siège, Riviera Attoban" style={{ ...s.champ, minWidth: "220px" }} /></label>
          <button type="submit" style={s.btnPrimaire}>Planifier</button>
        </form>
        <div style={{ ...s.note, marginTop: "8px" }}>
          Les mandataires actifs de l'organe sont conviés d'office : enregistrez-les d'abord dans « Organes et mandats ».
        </div>
      </Carte>

      <Etat ressource={reunions}>
        {(liste) => (
          <Carte titre={`${liste.length} réunion(s)`}>
            {liste.length === 0 ? <div style={s.centre}>Aucune réunion planifiée.</div> : (
              <table style={s.table}>
                <thead>
                  <tr>{["Séance", "Type", "Date", "Lieu", "Statut"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {liste.map((reunion) => (
                    <tr key={reunion.id}>
                      <td style={s.td}>
                        <Link to={`/gouvernance/reunions/${reunion.id}`} style={s.lien}>{reunion.organe_code} — {reunion.organe_nom}</Link>
                      </td>
                      <td style={s.td}>{TYPES_REUNION[reunion.type]}</td>
                      <td style={s.td}>{dateFr(reunion.date)}</td>
                      <td style={s.td}>{texte(reunion.lieu)}</td>
                      <td style={s.td}>
                        <Pastille niveau={reunion.statut === "tenue" ? "vert" : ""}>{STATUTS_REUNION[reunion.statut]}</Pastille>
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
