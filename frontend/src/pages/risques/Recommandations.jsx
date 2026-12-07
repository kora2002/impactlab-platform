import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, pct, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, messageErreur } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix } from "../projets/ui";
import { ROUGE_RETARD, SOURCES, STATUTS_RECO, options } from "./outils";

const COLONNES = ["Recommandation", "Source", "Responsable", "Échéance", "Statut", "Preuve de mise en œuvre", ""];
const VIDE = { libelle: "", source: "controle_interne", mission: "", date_emission: "", responsable: "", echeance: "" };

// Suivi des recommandations d'audit (M28-12) : plan d'actions, échéances, preuves, taux de mise en œuvre présenté au CA.
export default function Recommandations({ peutEcrire }) {
  const ressource = useDonnees("risques/recommandations/");
  const intervenants = useDonnees("projets/intervenants/");
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const personnes = (intervenants.data || []).map((p) => [p.id, p.nom]);

  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { ressource.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("risques/recommandations/", {
      ...form, responsable: form.responsable || null, echeance: form.echeance || null, date_emission: form.date_emission || null,
    })).then((ok) => { if (ok) setForm(VIDE); });
  };
  const saisir = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });

  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {({ taux, recommandations }) => (
          <div>
            <div style={grilleChiffres}>
              <Chiffre libelle="Taux de mise en œuvre" note="hors recommandations abandonnées">{pct(taux, 0)}</Chiffre>
              <Chiffre libelle="Recommandations ouvertes">
                {recommandations.filter((r) => ["a_lancer", "en_cours"].includes(r.statut)).length}
              </Chiffre>
              <Chiffre libelle="En retard">{recommandations.filter((r) => r.en_retard).length}</Chiffre>
            </div>

            {peutEcrire && (
              <Carte titre="Nouvelle recommandation" style={{ marginBottom: "1rem" }}>
                <form onSubmit={ajouter} style={formLigne}>
                  <label>Recommandation<br /><input required value={form.libelle} onChange={saisir("libelle")} style={{ ...s.champ, minWidth: "260px" }} /></label>
                  <label>Source<br /><Choix valeur={form.source} libelle="Source" options={options(SOURCES)} onChange={(source) => setForm({ ...form, source })} /></label>
                  <label>Mission ou rapport<br /><input value={form.mission} onChange={saisir("mission")} placeholder="Audit des comptes 2026" style={s.champ} /></label>
                  <label>Émise le<br /><input type="date" value={form.date_emission} onChange={saisir("date_emission")} style={s.champ} /></label>
                  <label>Responsable<br />
                    <Choix valeur={form.responsable} vide="—" libelle="Responsable" options={personnes} onChange={(responsable) => setForm({ ...form, responsable })} />
                  </label>
                  <label>Échéance<br /><input type="date" value={form.echeance} onChange={saisir("echeance")} style={s.champ} /></label>
                  <button type="submit" style={s.btnPrimaire}>Ajouter</button>
                </form>
              </Carte>
            )}

            <Carte titre={`${recommandations.length} recommandation(s)`}>
              {recommandations.length === 0 ? <div style={s.centre}>Aucune recommandation suivie.</div> : (
                <div style={{ overflowX: "auto" }}>
                  <table style={s.table}>
                    <thead><tr>{COLONNES.map((c) => <th key={c} style={s.th}>{c}</th>)}</tr></thead>
                    <tbody>
                      {recommandations.map((r) => {
                        const url = `risques/recommandations/${r.id}/`;
                        const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
                        return (
                          <tr key={r.id}>
                            <td style={{ ...s.td, minWidth: "220px" }}>
                              {r.libelle}
                              <div style={s.note}>{[r.mission, r.date_emission && `émise le ${dateFr(r.date_emission)}`].filter(Boolean).join(", ")}</div>
                            </td>
                            <td style={s.td}>{SOURCES[r.source]}</td>
                            <td style={s.td}>
                              <Choix valeur={r.responsable} vide="—" libelle={`Responsable — ${r.libelle}`} peutEcrire={peutEcrire}
                                options={personnes} onChange={modifier("responsable")} />
                            </td>
                            <td style={{ ...s.td, color: r.en_retard ? ROUGE_RETARD : undefined, fontWeight: r.en_retard ? 600 : undefined }}>
                              <Saisie key={String(r.echeance)} type="date" valeur={r.echeance} largeur={140} afficher={dateFr} peutEcrire={peutEcrire}
                                libelle={`Échéance — ${r.libelle}`} onSauve={modifier("echeance")} />
                            </td>
                            <td style={s.td}>
                              <Choix valeur={r.statut} libelle={`Statut — ${r.libelle}`} peutEcrire={peutEcrire}
                                options={options(STATUTS_RECO)} onChange={modifier("statut")} />
                            </td>
                            <td style={s.td}>
                              <Saisie key={r.preuve} type="text" valeur={r.preuve} largeur={200} peutEcrire={peutEcrire}
                                libelle={`Preuve — ${r.libelle}`} onSauve={modifier("preuve", "")} />
                            </td>
                            <td style={s.td}>
                              {peutEcrire && (
                                <button style={btnLigne} onClick={() => {
                                  if (window.confirm(`Supprimer « ${r.libelle} » ?`)) envoyer(api.delete(url));
                                }}>Supprimer</button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}
