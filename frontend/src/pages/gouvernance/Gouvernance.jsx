import { Link, useSearchParams } from "react-router-dom";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { NIVEAU_ALERTE } from "./outils";
import Organes from "./Organes";
import Reunions from "./Reunions";
import Decisions from "./Decisions";

const ONGLETS = [
  ["tableau",   "Tableau de bord",    TableauDeBord],
  ["organes",   "Organes et mandats", Organes],
  ["reunions",  "Réunions",           Reunions],
  ["decisions", "Décisions",          Decisions],
];

// Gouvernance statutaire (IMPACT'LAB 360, modules M01 à M03). L'onglet vit dans l'adresse.
export default function Gouvernance() {
  const [params, setParams] = useSearchParams();
  const onglet = params.get("onglet") || "tableau";
  const Contenu = (ONGLETS.find(([code]) => code === onglet) || ONGLETS[0])[2];

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Gouvernance</h1>
          <p style={s.sousTitre}>Organes, mandats, réunions statutaires, procès-verbaux et suivi des décisions</p>
        </div>
      </div>
      <div style={styles.onglets} role="tablist">
        {ONGLETS.map(([code, libelle]) => (
          <button key={code} role="tab" aria-selected={code === onglet}
            onClick={() => setParams({ onglet: code })} style={styles.onglet(code === onglet)}>
            {libelle}
          </button>
        ))}
      </div>
      <Contenu />
    </div>
  );
}

/** Conformité statutaire : réunions tenues face à la périodicité, mandats à échéance, décisions en retard. */
function TableauDeBord() {
  const ressource = useDonnees("gouvernance/tableau-de-bord/");
  return (
    <Etat ressource={ressource}>
      {(d) => (
        <div>
          <div style={s.grille(4)}>
            {d.organes.map((organe) => {
              const attendues = organe.reunions_attendues;
              return (
                <div key={organe.id} style={{ ...s.carte, padding: "1rem" }}>
                  <div style={{ fontSize: "12px", fontWeight: "700", color: "#666" }}>{organe.code}</div>
                  <div style={{ fontSize: "14px", fontWeight: "600", color: "#1a1a1a", marginBottom: "8px" }}>{organe.nom}</div>
                  {attendues ? (
                    <Pastille niveau={organe.reunions_tenues >= attendues ? "vert" : "orange"}>
                      {organe.reunions_tenues} / {attendues} réunions tenues en {d.annee}
                    </Pastille>
                  ) : <span style={s.note}>Pas de périodicité fixée</span>}
                  <div style={{ ...s.note, marginTop: "8px" }}>
                    {organe.reunions_a_venir} à venir · {organe.mandats} mandataire(s)
                  </div>
                </div>
              );
            })}
          </div>

          <div style={s.grille(2)}>
            <Carte titre={`Mandats arrivant à échéance (${d.mandats_a_echeance.length})`}>
              <Mandats mandats={d.mandats_a_echeance} vide="Aucun mandat à moins de 6 mois de son échéance." />
            </Carte>
            <Carte titre={`Nominations provisoires à ratifier par l'AG (${d.mandats_a_ratifier.length})`}>
              <Mandats mandats={d.mandats_a_ratifier} vide="Aucune nomination provisoire." />
            </Carte>
          </div>

          <Carte titre={`Décisions en retard (${d.actions_en_retard.length} sur ${d.actions_ouvertes} ouvertes)`}>
            {d.actions_en_retard.length === 0 ? <div style={s.note}>Aucune décision en retard.</div> : (
              <table style={s.table}>
                <thead>
                  <tr>{["Résolution", "Action", "Responsable", "Échéance"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {d.actions_en_retard.map((action) => (
                    <tr key={action.id}>
                      <td style={s.td}>{action.resolution}</td>
                      <td style={s.td}>{action.libelle}</td>
                      <td style={s.td}>{texte(action.responsable)}</td>
                      <td style={s.td}><Pastille niveau="rouge">{dateFr(action.echeance)}</Pastille></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div style={{ marginTop: "10px" }}>
              <Link to="/gouvernance?onglet=decisions" style={s.lien}>Voir toutes les décisions</Link>
            </div>
          </Carte>
        </div>
      )}
    </Etat>
  );
}

function Mandats({ mandats, vide }) {
  if (!mandats.length) return <div style={s.note}>{vide}</div>;
  return (
    <table style={s.table}>
      <tbody>
        {mandats.map((mandat) => (
          <tr key={mandat.id}>
            <td style={s.td}><strong>{mandat.personne}</strong> · {mandat.organe}{mandat.fonction ? ` · ${mandat.fonction}` : ""}</td>
            <td style={{ ...s.td, textAlign: "right" }}>
              {mandat.alerte
                ? <Pastille niveau={NIVEAU_ALERTE[mandat.alerte]}>{mandat.alerte} · {dateFr(mandat.date_fin)}</Pastille>
                : dateFr(mandat.date_fin)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const styles = {
  onglets: { display: "flex", gap: "4px", borderBottom: "2px solid #e5e7eb", marginBottom: "1rem", flexWrap: "wrap" },
  onglet: (actif) => ({
    width: "auto", borderRadius: 0,
    padding: "9px 16px", fontSize: "13px", fontWeight: "600", background: "none", cursor: "pointer",
    color: actif ? "#1F75BE" : "#666", border: "none",
    borderBottom: actif ? "3px solid #2A7A22" : "3px solid transparent", marginBottom: "-2px",
  }),
};
