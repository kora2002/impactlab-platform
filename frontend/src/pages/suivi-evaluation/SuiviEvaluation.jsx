import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, pct, s, useDonnees } from "../conductor/outils";
import { grilleChiffres } from "../projets/outils";
import { Chiffre } from "../projets/ui";
import Calendrier from "./Calendrier";
import Evaluations from "./Evaluations";
import Retours from "./Retours";
import { ROLES_ECRITURE_SE, STATUTS_PLAN, TEINTE_PLAN } from "./outils";

const ONGLETS = [
  { id: "tableau", libelle: "Tableau de bord", Contenu: TableauDeBord },
  { id: "calendrier", libelle: "Calendrier", Contenu: Calendrier },
  { id: "evaluations", libelle: "Évaluations", Contenu: Evaluations },
  { id: "retours", libelle: "Retours et plaintes", Contenu: Retours },
];
const ROUGE = { color: "#A3261B", fontWeight: 600 };
const COLONNES = ["Projet", "Plan de S&E", "Contrôles", "Prochaine échéance", "Échéances en retard", "Évaluations", "Recommandations ouvertes", "Retours ouverts"];

// Suivi-évaluation (IMPACT'LAB 360, module M25, pilotage). L'onglet vit dans l'adresse.
export default function SuiviEvaluation() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const actif = ONGLETS.find((onglet) => onglet.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Suivi-évaluation</h1>
          <p style={s.sousTitre}>Plans de suivi-évaluation des projets, calendrier des évaluations, réponse de la Direction et retours des bénéficiaires</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques du suivi-évaluation" />
      </div>
      <Contenu peutEcrire={ROLES_ECRITURE_SE.includes(utilisateur?.role)} />
    </div>
  );
}

/** Un projet par ligne : où en est son plan, sa prochaine échéance, ce qui est en retard. */
function TableauDeBord() {
  const ressource = useDonnees("suivi-evaluation/tableau-de-bord/");
  const retard = (nombre) => (nombre ? <span style={ROUGE}>{nombre}</span> : "0");
  const dont = (total, enRetard) => <>{total}{enRetard ? <span style={ROUGE}> · {enRetard} en retard</span> : null}</>;

  return (
    <Etat ressource={ressource}>
      {(projets) => {
        const somme = (cle) => projets.reduce((total, p) => total + (p[cle] || 0), 0);
        return (
          <div>
            <div style={grilleChiffres}>
              <Chiffre libelle="Projets avec un plan validé par la Direction" note={`sur ${projets.length} projet(s)`}>
                {projets.filter((p) => p.plan === "valide_de").length}
              </Chiffre>
              <Chiffre libelle="Échéances d'évaluation en retard">{somme("echeances_en_retard")}</Chiffre>
              <Chiffre libelle="Recommandations en retard">{somme("recommandations_en_retard")}</Chiffre>
              <Chiffre libelle="Retours sans réponse après 15 jours">{somme("retours_en_retard")}</Chiffre>
            </div>
            <Carte>
              {projets.length === 0 ? <div style={s.centre}>Aucun projet.</div> : (
                <div style={{ overflowX: "auto" }}>
                  <table style={s.table}>
                    <thead><tr>{COLONNES.map((c) => <th key={c} style={s.th}>{c}</th>)}</tr></thead>
                    <tbody>
                      {projets.map((p) => (
                        <tr key={p.id}>
                          <td style={{ ...s.td, minWidth: "200px" }}>
                            <Link to={`/suivi-evaluation/projets/${p.id}`} style={s.lien}>{p.code}</Link>
                            <div style={s.note}>{p.intitule}</div>
                          </td>
                          <td style={s.td}>{p.plan ? <Pastille niveau={TEINTE_PLAN[p.plan]}>{STATUTS_PLAN[p.plan]}</Pastille> : <span style={ROUGE}>Aucun</span>}</td>
                          <td style={s.td}>{p.anomalies === null ? "—" : retard(p.anomalies)}</td>
                          <td style={{ ...s.td, minWidth: "170px" }}>
                            {p.prochaine_echeance ? <>{p.prochaine_echeance.libelle}<div style={s.note}>{dateFr(p.prochaine_echeance.date)}</div></> : "—"}
                          </td>
                          <td style={s.td}>{retard(p.echeances_en_retard)}</td>
                          <td style={s.td}>{p.evaluations}</td>
                          <td style={s.td}>
                            {dont(p.recommandations_ouvertes, p.recommandations_en_retard)}
                            {p.taux_recommandations !== null && <div style={s.note}>{pct(p.taux_recommandations, 0)} mises en œuvre</div>}
                          </td>
                          <td style={s.td}>{dont(p.retours_ouverts, p.retours_en_retard)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}
