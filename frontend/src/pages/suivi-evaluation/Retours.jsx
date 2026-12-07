import { Fragment, useState } from "react";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix } from "../projets/ui";
import { Texte } from "../risques/ui";
import { CANAUX, STATUTS_RETOUR, TYPES_RETOUR } from "./outils";

const COLONNES = ["Reçu le", "Objet", "Type", "Canal", "Projet", "Statut", "Réponse", ""];
const VIDE = { date_reception: aujourdHui(), canal: "formulaire", type: "plainte", projet: "", objet: "", sensible: false };

// Retours et plaintes des bénéficiaires (M25-13) : enregistrement, réponse, délai de 15 jours.
export default function Retours({ peutEcrire }) {
  const ressource = useDonnees("suivi-evaluation/retours/");
  const projets = useDonnees("projets/");
  const [form, setForm] = useState(VIDE);
  const [ouvert, setOuvert] = useState(null);
  const [erreur, setErreur] = useState("");

  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { ressource.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const enregistrer = (e) => {
    e.preventDefault();
    envoyer(api.post("suivi-evaluation/retours/", { ...form, projet: form.projet || null })).then((ok) => { if (ok) setForm(VIDE); });
  };
  const champ = (nom) => ({ valeur: form[nom], onChange: (valeur) => setForm({ ...form, [nom]: valeur }) });

  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {peutEcrire && (
        <Carte titre="Enregistrer un retour" style={{ marginBottom: "1rem" }}>
          <form onSubmit={enregistrer} style={formLigne}>
            <label>Reçu le<br /><input type="date" required value={form.date_reception} onChange={(e) => setForm({ ...form, date_reception: e.target.value })} style={s.champ} /></label>
            <label>Objet<br /><input required value={form.objet} onChange={(e) => setForm({ ...form, objet: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <label>Type<br /><Choix {...champ("type")} libelle="Type de retour" options={Object.entries(TYPES_RETOUR)} /></label>
            <label>Canal<br /><Choix {...champ("canal")} libelle="Canal" options={Object.entries(CANAUX)} /></label>
            <label>Projet<br /><Choix {...champ("projet")} vide="—" libelle="Projet concerné" options={(projets.data || []).map((p) => [p.id, p.code])} /></label>
            <label style={{ display: "flex", alignItems: "center", gap: "6px", paddingBottom: "8px" }}>
              <input type="checkbox" checked={form.sensible} onChange={(e) => setForm({ ...form, sensible: e.target.checked })} />
              Cas sensible (éthique ou protection)
            </label>
            <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
          </form>
        </Carte>
      )}

      <Etat ressource={ressource}>
        {(retours) => (
          <Carte titre={`${retours.length} retour(s)`}>
            {retours.length === 0 ? <div style={s.centre}>Aucun retour enregistré.</div> : (
              <div style={{ overflowX: "auto" }}>
                <table style={s.table}>
                  <thead><tr>{COLONNES.map((c) => <th key={c} style={s.th}>{c}</th>)}</tr></thead>
                  <tbody>
                    {retours.map((r) => (
                      <Fragment key={r.id}>
                        <tr>
                          <td style={{ ...s.td, whiteSpace: "nowrap" }}>{dateFr(r.date_reception)}</td>
                          <td style={{ ...s.td, minWidth: "200px" }}>
                            {r.objet} {r.sensible && <Pastille niveau="rouge">sensible</Pastille>}
                          </td>
                          <td style={s.td}>{TYPES_RETOUR[r.type]}</td>
                          <td style={s.td}>{CANAUX[r.canal]}</td>
                          <td style={s.td}>{texte(r.projet_code)}</td>
                          <td style={s.td}>
                            <Choix valeur={r.statut} libelle={`Statut — ${r.objet}`} peutEcrire={peutEcrire} options={Object.entries(STATUTS_RETOUR)}
                              onChange={(statut) => envoyer(api.patch(`suivi-evaluation/retours/${r.id}/`, { statut }))} />
                          </td>
                          <td style={{ ...s.td, whiteSpace: "nowrap" }}>
                            {r.en_retard ? <span style={{ color: "#A3261B", fontWeight: 600 }}>En retard</span>
                              : r.delai !== null ? `En ${r.delai} jour(s)` : "Dans les délais"}
                          </td>
                          <td style={{ ...s.td, whiteSpace: "nowrap" }}>
                            <button style={btnLigne} aria-expanded={ouvert === r.id} onClick={() => setOuvert(ouvert === r.id ? null : r.id)}>
                              {ouvert === r.id ? "Fermer" : "Détails"}
                            </button>
                            {peutEcrire && (
                              <button style={btnLigne} onClick={() => {
                                if (window.confirm(`Supprimer le retour « ${r.objet} » ?`)) envoyer(api.delete(`suivi-evaluation/retours/${r.id}/`));
                              }}>Supprimer</button>
                            )}
                          </td>
                        </tr>
                        {ouvert === r.id && (
                          <tr>
                            <td colSpan={COLONNES.length} style={{ ...s.td, background: "#FAFAFA" }}>
                              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "12px" }}>
                                {[["description", "Description"], ["reponse", "Réponse apportée"]].map(([nom, libelle]) => (
                                  <div key={nom}>
                                    <div style={{ fontSize: "12px", fontWeight: 600, color: "#71717A", marginBottom: "4px" }}>{libelle}</div>
                                    <Texte key={r[nom]} valeur={r[nom]} libelle={libelle} peutEcrire={peutEcrire}
                                      onSauve={(valeur) => envoyer(api.patch(`suivi-evaluation/retours/${r.id}/`, { [nom]: valeur }))} />
                                  </div>
                                ))}
                              </div>
                              {r.date_reponse && <div style={{ ...s.note, marginTop: "8px" }}>Réponse consignée le {dateFr(r.date_reponse)}.</div>}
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
