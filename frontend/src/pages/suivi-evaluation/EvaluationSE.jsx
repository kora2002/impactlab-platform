import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, pct, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Chiffre, Choix } from "../projets/ui";
import { Rubrique, Texte } from "../risques/ui";
import {
  CRITERES, MODES, NOTES, REPONSES, ROLES_ECRITURE_SE, STATUTS_ACTION, STATUTS_EVALUATION, TYPES_EVALUATION, note,
} from "./outils";

const COLONNES_RECO = ["Recommandation", "Réponse de la Direction", "Motif", "Action décidée", "Responsable", "Échéance", "Statut", ""];
const colonnes = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" };

// Fiche d'une évaluation : matrice des critères du CAD de l'OCDE (M25-10) et réponse de la Direction (M25-11).
export default function EvaluationSE() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const peutEcrire = ROLES_ECRITURE_SE.includes(utilisateur?.role);
  const ressource = useDonnees(`suivi-evaluation/evaluations/${id}/`);
  const intervenants = useDonnees("projets/intervenants/");
  const [erreur, setErreur] = useState("");
  const personnes = (intervenants.data || []).map((p) => [p.id, p.nom]);

  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { ressource.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };

  return (
    <Etat ressource={ressource}>
      {(ev) => {
        const url = `suivi-evaluation/evaluations/${ev.id}/`;
        const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
        const critere = (code, champ, valeur) => envoyer(api.patch(url, {
          criteres: { ...ev.criteres, [code]: { ...(ev.criteres[code] || {}), [champ]: valeur } },
        }));
        return (
          <div>
            <div style={{ marginBottom: "10px" }}><Link to={`/suivi-evaluation/projets/${ev.projet}`} style={s.lien}>← Suivi-évaluation du projet {ev.projet_code}</Link></div>
            <div style={s.bandeau}>
              <div>
                <div style={{ fontWeight: "700", fontSize: "16px" }}>{ev.intitule}</div>
                <div style={{ fontSize: "12px", opacity: 0.85 }}>{ev.projet_code} · {TYPES_EVALUATION[ev.type]} · {MODES[ev.mode]}</div>
              </div>
              <label style={{ fontSize: "13px" }}>
                Statut{" "}
                <Choix valeur={ev.statut} options={Object.entries(STATUTS_EVALUATION)} peutEcrire={peutEcrire} libelle="Statut de l'évaluation"
                  onChange={modifier("statut")} />
              </label>
            </div>
            {erreur && <div style={s.erreur}>{erreur}</div>}

            <div style={colonnes}>
              <Carte titre="Évaluation">
                <div style={formLigne}>
                  <label>Type<br /><Choix valeur={ev.type} libelle="Type" peutEcrire={peutEcrire} options={Object.entries(TYPES_EVALUATION)} onChange={modifier("type")} /></label>
                  <label>Mode<br /><Choix valeur={ev.mode} libelle="Mode" peutEcrire={peutEcrire} options={Object.entries(MODES)} onChange={modifier("mode")} /></label>
                  <label>Évaluateur<br />
                    <Saisie key={ev.evaluateur} type="text" valeur={ev.evaluateur} largeur={200} peutEcrire={peutEcrire} libelle="Évaluateur" onSauve={modifier("evaluateur", "")} />
                  </label>
                  <label>Début<br />
                    <Saisie key={`d${ev.date_debut}`} type="date" valeur={ev.date_debut} largeur={140} afficher={dateFr} peutEcrire={peutEcrire} libelle="Début" onSauve={modifier("date_debut")} />
                  </label>
                  <label>Fin<br />
                    <Saisie key={`f${ev.date_fin}`} type="date" valeur={ev.date_fin} largeur={140} afficher={dateFr} peutEcrire={peutEcrire} libelle="Fin" onSauve={modifier("date_fin")} />
                  </label>
                </div>
                <div style={{ height: "12px" }} />
                <Rubrique libelle="Conclusion">
                  <Texte key={ev.conclusion} valeur={ev.conclusion} libelle="Conclusion" peutEcrire={peutEcrire} lignes={4} onSauve={modifier("conclusion", "")} />
                </Rubrique>
              </Carte>
              <div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem", marginBottom: "1rem" }}>
                  <Chiffre libelle="Note moyenne des critères">{note(ev.note)}</Chiffre>
                  <Chiffre libelle="Recommandations mises en œuvre" note="parmi celles acceptées">{pct(ev.taux, 0)}</Chiffre>
                </div>
                <Carte titre="Critères du CAD de l'OCDE">
                  {CRITERES.map(([code, libelle]) => (
                    <div key={code} style={{ display: "grid", gridTemplateColumns: "110px 190px minmax(0, 1fr)", gap: "8px", alignItems: "center", padding: "6px 0", borderBottom: "1px solid #F4F4F5" }}>
                      <strong style={{ fontSize: "13px" }}>{libelle}</strong>
                      <Choix valeur={ev.criteres[code]?.note} vide="Non noté" libelle={`Note — ${libelle}`} peutEcrire={peutEcrire}
                        options={NOTES} onChange={(valeur) => critere(code, "note", valeur === "" ? null : Number(valeur))} />
                      <Saisie key={`${code}${ev.criteres[code]?.commentaire}`} type="text" valeur={ev.criteres[code]?.commentaire} largeur="100%"
                        peutEcrire={peutEcrire} libelle={`Commentaire — ${libelle}`} onSauve={(valeur) => critere(code, "commentaire", valeur)} />
                    </div>
                  ))}
                </Carte>
              </div>
            </div>

            <Carte titre="Recommandations et réponse de la Direction">
              <Recommandations evaluation={ev} personnes={personnes} peutEcrire={peutEcrire} envoyer={envoyer} />
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}

function Recommandations({ evaluation, personnes, peutEcrire, envoyer }) {
  const [libelle, setLibelle] = useState("");
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("suivi-evaluation/recommandations/", { evaluation: evaluation.id, libelle })).then((ok) => { if (ok) setLibelle(""); });
  };
  return (
    <div>
      {evaluation.recommandations.length === 0 ? <div style={s.note}>Aucune recommandation.</div> : (
        <div style={{ overflowX: "auto" }}>
          <table style={s.table}>
            <thead><tr>{COLONNES_RECO.map((c) => <th key={c} style={s.th}>{c}</th>)}</tr></thead>
            <tbody>
              {evaluation.recommandations.map((r) => {
                const url = `suivi-evaluation/recommandations/${r.id}/`;
                const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
                return (
                  <tr key={r.id}>
                    <td style={{ ...s.td, minWidth: "200px" }}>{r.libelle}</td>
                    <td style={s.td}>
                      <Choix valeur={r.reponse} libelle={`Réponse — ${r.libelle}`} peutEcrire={peutEcrire} options={Object.entries(REPONSES)} onChange={modifier("reponse")} />
                    </td>
                    <td style={s.td}>
                      <Saisie key={`m${r.motif}`} type="text" valeur={r.motif} largeur={180} peutEcrire={peutEcrire}
                        libelle={`Motif — ${r.libelle}`} onSauve={modifier("motif", "")} />
                    </td>
                    <td style={s.td}>
                      <Saisie key={`a${r.action}`} type="text" valeur={r.action} largeur={180} peutEcrire={peutEcrire}
                        libelle={`Action — ${r.libelle}`} onSauve={modifier("action", "")} />
                    </td>
                    <td style={s.td}>
                      <Choix valeur={r.responsable} vide="—" libelle={`Responsable — ${r.libelle}`} peutEcrire={peutEcrire} options={personnes} onChange={modifier("responsable")} />
                    </td>
                    <td style={{ ...s.td, color: r.en_retard ? "#A3261B" : undefined, fontWeight: r.en_retard ? 600 : undefined }}>
                      <Saisie key={`e${r.echeance}`} type="date" valeur={r.echeance} largeur={140} afficher={dateFr} peutEcrire={peutEcrire}
                        libelle={`Échéance — ${r.libelle}`} onSauve={modifier("echeance")} />
                    </td>
                    <td style={s.td}>
                      <Choix valeur={r.statut} libelle={`Statut — ${r.libelle}`} peutEcrire={peutEcrire} options={Object.entries(STATUTS_ACTION)} onChange={modifier("statut")} />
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
      <div style={{ ...s.note, marginTop: "8px" }}>Une réponse « partiellement acceptée » ou « rejetée » demande un motif : saisissez-le avant de changer la réponse.</div>
      {peutEcrire && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "12px" }}>
          <label>Nouvelle recommandation<br />
            <input required value={libelle} onChange={(e) => setLibelle(e.target.value)} style={{ ...s.champ, minWidth: "320px" }} />
          </label>
          <button type="submit" style={s.btnSecondaire}>Ajouter</button>
        </form>
      )}
    </div>
  );
}
