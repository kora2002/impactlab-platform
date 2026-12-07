import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { pct, s, telecharger, useDonnees } from "../conductor/outils";
import { STATUTS_PTBA, btnLigne, fcfa, messageErreur } from "./outils";

const NATURES = [
  ["personnel", "Personnel"], ["fonctionnement", "Fonctionnement"], ["activites", "Activités"],
  ["investissements", "Investissements"], ["imprevus", "Imprévus"],
];
const MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];

// PTBA (M08) : la tranche d'une année du plan, avec budget par nature et chronogramme mensuel.
export default function Ptba({ plan, peutEcrire }) {
  const liste = useDonnees("planification/ptbas/", { plan: plan.id });
  const [annee, setAnnee] = useState(plan.annees[0]);
  const [erreur, setErreur] = useState("");

  const generer = () => {
    setErreur("");
    api.post("planification/ptbas/", { plan: plan.id, annee })
      .then(liste.recharger)
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <Etat ressource={liste}>
      {(ptbas) => {
        const courant = ptbas.find((ptba) => ptba.annee === annee);
        return (
          <div>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "1rem", alignItems: "center", fontSize: "13px", color: "#71717A" }}>
              Année
              {plan.annees.map((a) => (
                <button key={a} onClick={() => setAnnee(a)} aria-pressed={a === annee}
                  style={{ ...btnLigne, marginLeft: 0, padding: "6px 12px", fontSize: "12px", background: a === annee ? "#EEF5F7" : "#fff" }}>
                  {a}{ptbas.some((ptba) => ptba.annee === a) ? " ✓" : ""}
                </button>
              ))}
            </div>
            {erreur && <div style={s.erreur}>{erreur}</div>}
            {courant
              ? <Matrice key={courant.id} ptbaId={courant.id} plan={plan} peutEcrire={peutEcrire} onSupprime={liste.recharger} />
              : (
                <Carte>
                  <div style={s.centre}>
                    Aucun PTBA pour {annee}.
                    {peutEcrire && (
                      <div style={{ marginTop: "12px" }}>
                        <button onClick={generer} style={s.btnPrimaire}>Générer le PTBA {annee} à partir du plan</button>
                        <div style={{ ...s.note, marginTop: "8px" }}>
                          Reprend les actions qui ont un budget ou une cible en {annee}, avec leur budget et leur financement extérieur.
                        </div>
                      </div>
                    )}
                  </div>
                </Carte>
              )}
          </div>
        );
      }}
    </Etat>
  );
}

function Matrice({ ptbaId, plan, peutEcrire, onSupprime }) {
  const ressource = useDonnees(`planification/ptbas/${ptbaId}/`);
  const [erreur, setErreur] = useState("");
  const url = `planification/ptbas/${ptbaId}/`;

  const envoyer = (requete, ensuite = ressource.recharger) => {
    setErreur("");
    requete.then(ensuite).catch((err) => setErreur(messageErreur(err)));
  };
  const modifierLigne = (ligne, changement) => envoyer(api.patch(`planification/lignes-ptba/${ligne.id}/`, changement));
  const basculerMois = (ligne, mois) => modifierLigne(ligne, {
    mois: ligne.mois.includes(mois) ? ligne.mois.filter((m) => m !== mois) : [...ligne.mois, mois],
  });

  return (
    <Etat ressource={ressource}>
      {(d) => (
        <div>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <div style={s.grille(4)}>
            <Chiffre titre={`Budget ${d.annee}`} valeur={`${fcfa(d.totaux.budget)} FCFA`}
              note={`MAB : ${fcfa(d.totaux.budget_mab)} · écart ${fcfa(d.totaux.budget - d.totaux.budget_mab)}`} />
            <Chiffre titre="Personnel et fonctionnement"
              valeur={<Pastille niveau={d.regle_respectee ? "vert" : "rouge"}>{pct(d.part_fonctionnement, 0)}</Pastille>}
              note={`Plafond : ${pct(d.plafond_fonctionnement, 0)} du budget`} />
            <Chiffre titre="Financement extérieur" valeur={`${fcfa(d.totaux.financement_exterieur)} FCFA`}
              note={`${pct(d.totaux.budget ? d.totaux.financement_exterieur / d.totaux.budget : null, 0)} du budget`} />
            <div style={{ ...s.carte, padding: "1rem", fontSize: "13px", color: "#71717A" }}>
              <label>Statut<br />
                <select value={d.statut} disabled={!peutEcrire} style={{ ...s.champ, width: "100%" }}
                  onChange={(e) => envoyer(api.patch(url, { statut: e.target.value }))}>
                  {Object.entries(STATUTS_PTBA).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
                </select>
              </label>
              {peutEcrire && (
                <label style={{ display: "block", marginTop: "8px" }}>Plafond (%){" "}
                  <input key={d.plafond_fonctionnement} type="number" min="0" max="100" defaultValue={Math.round(d.plafond_fonctionnement * 100)}
                    style={{ ...s.champ, width: "70px", padding: "4px 6px" }}
                    onBlur={(e) => envoyer(api.patch(url, { plafond_fonctionnement: Number(e.target.value) / 100 }))} />
                </label>
              )}
            </div>
          </div>

          {d.anomalies.length === 0
            ? <div style={s.succes}>Contrôles du PTBA : aucune anomalie.</div>
            : (
              <div style={s.avertissement}>
                <strong>{d.anomalies.length} point(s) à traiter</strong>
                {d.anomalies.map((a, i) => (
                  <div key={i}>{a.type}{a.action ? ` — ${a.action}` : ""}{a.detail ? ` : ${a.detail}` : ""}</div>
                ))}
              </div>
            )}

          <Carte>
            <div style={{ overflowX: "auto" }}>
              <table style={s.table}>
                <thead>
                  <tr>
                    <th style={s.th}>Objectif / Axe / Action</th>
                    <th style={styles.thNombre}>Budget MAB</th>
                    {NATURES.map(([code, libelle]) => <th key={code} style={styles.thNombre}>{libelle}</th>)}
                    <th style={styles.thNombre}>Budget {d.annee}</th>
                    <th style={styles.thNombre}>Financement ext.</th>
                    {MOIS.map((mois) => <th key={mois} style={{ ...s.th, padding: "8px 3px" }} title={mois}>{mois[0]}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {d.objectifs.map((objectif) => (
                    <Groupe key={`o${objectif.numero}`} libelle={`OS ${objectif.numero} — ${objectif.libelle}`} totaux={objectif.totaux} style={styles.ligneObjectif}>
                      {objectif.axes.map((axe) => (
                        <Groupe key={`a${axe.numero}`} libelle={`Axe ${axe.numero} — ${axe.libelle}`} totaux={axe.totaux} style={styles.ligneAxe} retrait="22px">
                          {axe.lignes.map((ligne) => (
                            <tr key={ligne.id}>
                              <td style={{ ...s.td, paddingLeft: "44px" }}>
                                {ligne.action}
                                {ligne.indicateurs.filter((i) => i.cible !== null).map((i) => (
                                  <div key={i.libelle} style={s.note}>{i.libelle} : cible {i.cible} {i.unite}</div>
                                ))}
                              </td>
                              <td style={styles.tdNombre}>{fcfa(ligne.budget_mab)}</td>
                              {NATURES.map(([code, libelle]) => (
                                <td key={code} style={styles.tdNombre}>
                                  <Montant key={ligne[code]} valeur={ligne[code]} peutEcrire={peutEcrire}
                                    libelle={`${libelle} — ${ligne.action}`} onSauve={(valeur) => modifierLigne(ligne, { [code]: valeur })} />
                                </td>
                              ))}
                              <td style={{ ...styles.tdNombre, fontWeight: "700" }}>
                                {fcfa(ligne.budget)}
                                {ligne.ecart_mab !== 0 && <div><Pastille niveau="orange">{ligne.ecart_mab > 0 ? "+" : ""}{fcfa(ligne.ecart_mab)}</Pastille></div>}
                              </td>
                              <td style={styles.tdNombre}>
                                <Montant key={ligne.financement_exterieur} valeur={ligne.financement_exterieur} peutEcrire={peutEcrire}
                                  libelle={`Financement extérieur — ${ligne.action}`}
                                  onSauve={(valeur) => modifierLigne(ligne, { financement_exterieur: valeur })} />
                              </td>
                              {MOIS.map((nom, i) => (
                                <td key={nom} style={{ ...s.td, padding: "8px 3px", textAlign: "center" }}>
                                  <input type="checkbox" checked={ligne.mois.includes(i + 1)} disabled={!peutEcrire}
                                    aria-label={`${nom} — ${ligne.action}`} onChange={() => basculerMois(ligne, i + 1)} />
                                </td>
                              ))}
                            </tr>
                          ))}
                        </Groupe>
                      ))}
                    </Groupe>
                  ))}
                  <Groupe libelle={`TOTAL PTBA ${d.annee}`} totaux={d.totaux} style={styles.ligneTotal} />
                </tbody>
              </table>
            </div>
            <div style={{ display: "flex", gap: "10px", marginTop: "12px", flexWrap: "wrap" }}>
              <button style={s.btnSecondaire}
                onClick={() => telecharger(`${url}export/`, `PTBA_${d.annee}_${plan.code}.xlsx`)}>
                Exporter en Excel
              </button>
              {peutEcrire && (
                <button style={s.btnSecondaire}
                  onClick={() => window.confirm(`Supprimer le PTBA ${d.annee} et sa ventilation ?`) && envoyer(api.delete(url), onSupprime)}>
                  Supprimer ce PTBA
                </button>
              )}
            </div>
          </Carte>
        </div>
      )}
    </Etat>
  );
}

/** Ligne de regroupement (objectif, axe, total) avec ses sous-totaux, suivie de ses lignes filles. */
function Groupe({ libelle, totaux, style, retrait = "10px", children }) {
  return (
    <>
      <tr style={style}>
        <td style={{ ...s.td, paddingLeft: retrait, color: "inherit" }}>{libelle}</td>
        <td style={{ ...styles.tdNombre, color: "inherit" }}>{fcfa(totaux.budget_mab)}</td>
        {NATURES.map(([code]) => <td key={code} style={{ ...styles.tdNombre, color: "inherit" }}>{fcfa(totaux[code])}</td>)}
        <td style={{ ...styles.tdNombre, color: "inherit" }}>{fcfa(totaux.budget)}</td>
        <td style={{ ...styles.tdNombre, color: "inherit" }}>{fcfa(totaux.financement_exterieur)}</td>
        <td colSpan={12} />
      </tr>
      {children}
    </>
  );
}

function Montant({ valeur, peutEcrire, libelle, onSauve }) {
  if (!peutEcrire) return fcfa(valeur);
  return (
    <input type="number" min="0" defaultValue={valeur || ""} aria-label={libelle}
      style={{ ...s.champ, width: "105px", padding: "4px 6px", textAlign: "right" }}
      onBlur={(e) => { if (Number(e.target.value || 0) !== valeur) onSauve(Number(e.target.value || 0)); }} />
  );
}

function Chiffre({ titre, valeur, note }) {
  return (
    <div style={{ ...s.carte, padding: "1rem" }}>
      <div style={{ fontSize: "12px", color: "#71717A", fontWeight: "600" }}>{titre}</div>
      <div style={{ fontSize: "20px", fontWeight: "700", color: "#1F75BE", margin: "6px 0" }}>{valeur}</div>
      <div style={{ fontSize: "11px", color: "#71717A" }}>{note}</div>
    </div>
  );
}

const styles = {
  thNombre:      { ...s.th, textAlign: "right" },
  tdNombre:      { ...s.td, textAlign: "right", whiteSpace: "nowrap" },
  ligneObjectif: { background: "#E4E4E7", fontWeight: "700" },
  ligneAxe:      { background: "#FAFAFA", fontWeight: "600" },
  ligneTotal:    { background: "#1F75BE", color: "#fff", fontWeight: "700" },
};
