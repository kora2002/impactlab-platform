import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "./ui";
import { dateFr, pct, s, texte, useDonnees } from "./outils";

const PAS = 200; // lignes affichées à la fois

export default function Alertes({ round, peutEcrire }) {
  const [vue, setVue] = useState("alertes");
  return (
    <div>
      <div style={{ display: "flex", gap: "8px", marginBottom: "1rem" }}>
        {[["alertes", "Alertes à traiter"], ["doublons", "Groupes de doublons"]].map(([code, libelle]) => (
          <button key={code} onClick={() => setVue(code)} aria-pressed={vue === code}
            style={vue === code ? s.btnPrimaire : s.btnSecondaire}>{libelle}</button>
        ))}
      </div>
      {vue === "alertes" ? <ListeAlertes round={round} /> : <Doublons round={round} peutEcrire={peutEcrire} />}
    </div>
  );
}

function ListeAlertes({ round }) {
  const ressource = useDonnees("conductor/alertes/", { round });
  const [type, setType] = useState("");
  const [limite, setLimite] = useState(PAS);

  return (
    <Etat ressource={ressource}>
      {(d) => {
        if (d.total === 0) return <div style={s.centre}>Aucune alerte au relevé du {dateFr(d.date_ref)}.</div>;
        const filtrees = type ? d.alertes.filter((a) => a.type === type) : d.alertes;
        return (
          <div>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "1rem" }}>
              <button onClick={() => setType("")} aria-pressed={type === ""} style={styles.filtre(type === "")}>
                Toutes ({d.total})
              </button>
              {d.par_type.map((t) => (
                <button key={t.type} onClick={() => { setType(t.type); setLimite(PAS); }}
                  aria-pressed={type === t.type} style={styles.filtre(type === t.type)}>
                  <Pastille niveau={t.niveau}>{t.nb}</Pastille> {t.type}
                </button>
              ))}
            </div>
            <Carte titre={`${filtrees.length} alerte(s) — relevé du ${dateFr(d.date_ref)}`}>
              <table style={s.table}>
                <thead>
                  <tr>{["Niveau", "Alerte", "Concerne", "Détail", "Jeune Leader", "Qui agit"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {filtrees.slice(0, limite).map((a, i) => (
                    <tr key={i}>
                      <td style={s.td}><Pastille niveau={a.niveau}>{a.niveau === "rouge" ? "Action requise" : "À surveiller"}</Pastille></td>
                      <td style={s.td}>{a.type}</td>
                      <td style={s.td}>
                        {a.jp_id ? <Link to={`/conductor/jp/${a.jp_id}`} style={s.lien}>{a.libelle}</Link>
                          : a.jl_id ? <Link to={`/conductor/jl/${a.jl_id}`} style={s.lien}>{a.libelle}</Link>
                          : a.libelle}
                      </td>
                      <td style={s.td}>{a.detail}</td>
                      <td style={s.td}>
                        {a.jp_id && a.jl_id ? <Link to={`/conductor/jl/${a.jl_id}`} style={s.lien}>{a.jl}</Link> : texte(a.jl)}
                      </td>
                      <td style={s.td}>{a.qui_agit}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {filtrees.length > limite && (
                <div style={{ textAlign: "center", marginTop: "1rem" }}>
                  <button onClick={() => setLimite(limite + PAS)} style={s.btnSecondaire}>
                    Afficher les suivantes ({filtrees.length - limite} restantes)
                  </button>
                </div>
              )}
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}

function Doublons({ round, peutEcrire }) {
  const ressource = useDonnees("conductor/doublons/", { round });
  const [erreur, setErreur] = useState("");

  const basculer = (groupe) => {
    setErreur("");
    api.post("conductor/doublons/", { round, groupe: groupe.groupe, traite: !groupe.traite })
      .then(ressource.recharger)
      .catch(() => setErreur("Modification impossible."));
  };

  return (
    <Etat ressource={ressource}>
      {(groupes) => {
        if (!groupes.length) return <div style={s.centre}>Aucun doublon importé pour ce Round.</div>;
        const restants = groupes.filter((g) => !g.traite).length;
        return (
          <Carte titre={`${restants} groupe(s) à traiter sur ${groupes.length} — la correction se fait dans Conductor`}>
            {erreur && <div style={s.erreur}>{erreur}</div>}
            <table style={s.table}>
              <thead>
                <tr>{["Groupe", "Probabilité", "Correspondance", "Fiches", "État"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {groupes.map((g) => (
                  <tr key={g.groupe} style={g.traite ? { opacity: 0.6 } : undefined}>
                    <td style={s.td}>{g.groupe}</td>
                    <td style={s.td}>
                      <Pastille niveau={g.probabilite >= 0.99 ? "rouge" : g.probabilite >= 0.7 ? "orange" : ""}>{pct(g.probabilite, 0)}</Pastille>
                    </td>
                    <td style={s.td}>{texte(g.type_correspondance)}</td>
                    <td style={s.td}>
                      {g.fiches.map((f, i) => (
                        <div key={i}>
                          <strong>{f.nom}</strong> — JL : {texte(f.jeune_leader)}, {texte(f.organisation)}, présence {pct(f.pct_presence, 0)}
                          {f.autre_partenaire && " (autre partenaire)"}
                        </div>
                      ))}
                    </td>
                    <td style={s.td}>
                      {peutEcrire
                        ? <button onClick={() => basculer(g)} style={s.btnSecondaire}>{g.traite ? "Rouvrir" : "Marquer traité"}</button>
                        : <Pastille niveau={g.traite ? "vert" : "orange"}>{g.traite ? "Traité" : "À traiter"}</Pastille>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Carte>
        );
      }}
    </Etat>
  );
}

const styles = {
  filtre: (actif) => ({
    width: "auto", padding: "6px 12px", borderRadius: "20px", fontSize: "12px", fontWeight: "600", cursor: "pointer",
    background: actif ? "#EEF5F7" : "#fff", color: "#3F3F46", border: actif ? "1px solid #1F75BE" : "1px solid #E4E4E7",
  }),
};
