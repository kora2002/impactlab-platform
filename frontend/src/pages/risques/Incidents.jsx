import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix } from "../projets/ui";
import { STATUTS_INCIDENT, TYPES_INCIDENT, options } from "./outils";
import { Rubrique, Texte } from "./ui";

const COLONNES = ["Date", "Incident", "Type", "Projet", "Risque", "Perte (FCFA)", "Statut", ""];
const VIDE = { date: aujourdHui(), titre: "", type: "autre", quasi_incident: false, projet: "", risque: "", perte: "" };
const ANALYSE = [["description", "Description"], ["causes", "Analyse des causes"], ["mesures", "Mesures correctives"], ["lecons", "Leçons apprises"]];

// Registre des incidents et quasi-incidents (M28-08) : déclaration, analyse, mesures correctives, leçons.
export default function Incidents({ peutEcrire }) {
  const ressource = useDonnees("risques/incidents/");
  const projets = useDonnees("projets/");
  const risques = useDonnees("risques/risques/");
  const [form, setForm] = useState(VIDE);
  const [ouvert, setOuvert] = useState(null);
  const [erreur, setErreur] = useState("");

  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { ressource.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const declarer = (e) => {
    e.preventDefault();
    envoyer(api.post("risques/incidents/", { ...form, projet: form.projet || null, risque: form.risque || null, perte: form.perte || 0 }))
      .then((ok) => { if (ok) setForm(VIDE); });
  };
  const champ = (nom) => ({ valeur: form[nom], onChange: (valeur) => setForm({ ...form, [nom]: valeur }) });
  const listeProjets = (projets.data || []).map((p) => [p.id, p.code]);
  const listeRisques = (risques.data || []).map((r) => [r.id, `${r.reference} · ${r.intitule}`]);

  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {peutEcrire && (
        <Carte titre="Déclarer un incident" style={{ marginBottom: "1rem" }}>
          <form onSubmit={declarer} style={formLigne}>
            <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
            <label>Incident<br /><input required value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <label>Type<br /><Choix {...champ("type")} libelle="Type d'incident" options={options(TYPES_INCIDENT)} /></label>
            <label>Projet<br /><Choix {...champ("projet")} vide="—" libelle="Projet concerné" options={listeProjets} /></label>
            <label>Risque lié<br /><Choix {...champ("risque")} vide="—" libelle="Risque lié" options={listeRisques} /></label>
            <label>Perte (FCFA)<br /><input type="number" min="0" value={form.perte} onChange={(e) => setForm({ ...form, perte: e.target.value })} style={{ ...s.champ, width: "130px" }} /></label>
            <label style={{ display: "flex", alignItems: "center", gap: "6px", paddingBottom: "8px" }}>
              <input type="checkbox" checked={form.quasi_incident} onChange={(e) => setForm({ ...form, quasi_incident: e.target.checked })} />
              Quasi-incident (sans dommage)
            </label>
            <button type="submit" style={s.btnPrimaire}>Déclarer</button>
          </form>
        </Carte>
      )}

      <Etat ressource={ressource}>
        {(incidents) => (
          <Carte titre={`${incidents.length} incident(s) et quasi-incident(s)`}>
            {incidents.length === 0 ? <div style={s.centre}>Aucun incident déclaré.</div> : (
              <div style={{ overflowX: "auto" }}>
                <table style={s.table}>
                  <thead><tr>{COLONNES.map((c) => <th key={c} style={s.th}>{c}</th>)}</tr></thead>
                  <tbody>
                    {incidents.map((i) => (
                      <Fragment key={i.id}>
                        <tr>
                          <td style={{ ...s.td, whiteSpace: "nowrap" }}>{dateFr(i.date)}</td>
                          <td style={s.td}>{i.titre} {i.quasi_incident && <Pastille>quasi-incident</Pastille>}</td>
                          <td style={s.td}>{TYPES_INCIDENT[i.type]}</td>
                          <td style={s.td}>{texte(i.projet_code)}</td>
                          <td style={s.td}>{i.risque ? <Link to={`/risques/${i.risque}`} style={s.lien}>{i.risque_reference}</Link> : "—"}</td>
                          <td style={{ ...s.td, textAlign: "right", whiteSpace: "nowrap" }}>{fcfa(i.perte)}</td>
                          <td style={s.td}>
                            <Choix valeur={i.statut} libelle={`Statut — ${i.titre}`} peutEcrire={peutEcrire} options={options(STATUTS_INCIDENT)}
                              onChange={(statut) => envoyer(api.patch(`risques/incidents/${i.id}/`, { statut }))} />
                          </td>
                          <td style={{ ...s.td, whiteSpace: "nowrap" }}>
                            <button style={btnLigne} aria-expanded={ouvert === i.id} onClick={() => setOuvert(ouvert === i.id ? null : i.id)}>
                              {ouvert === i.id ? "Fermer" : "Analyse"}
                            </button>
                            {peutEcrire && (
                              <button style={btnLigne} onClick={() => {
                                if (window.confirm(`Supprimer l'incident « ${i.titre} » ?`)) envoyer(api.delete(`risques/incidents/${i.id}/`));
                              }}>Supprimer</button>
                            )}
                          </td>
                        </tr>
                        {ouvert === i.id && (
                          <tr>
                            <td colSpan={COLONNES.length} style={{ ...s.td, background: "#FAFAFA" }}>
                              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "12px" }}>
                                {ANALYSE.map(([nom, libelle]) => (
                                  <Rubrique key={nom} libelle={libelle}>
                                    <Texte key={i[nom]} valeur={i[nom]} libelle={libelle} peutEcrire={peutEcrire}
                                      onSauve={(valeur) => envoyer(api.patch(`risques/incidents/${i.id}/`, { [nom]: valeur }))} />
                                  </Rubrique>
                                ))}
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Carte>
        )}
      </Etat>
    </div>
  );
}
