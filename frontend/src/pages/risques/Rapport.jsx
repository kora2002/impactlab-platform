import { useState } from "react";
import { Link } from "react-router-dom";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, pct, s, telecharger, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { MOUVEMENTS, NIVEAUX, SOURCES, STATUTS_ACTION, STATUTS_INCIDENT, STATUTS_RECO, TYPES_INCIDENT } from "./outils";
import { Cote } from "./ui";

const espace = { marginBottom: "1rem" };
const colonnes = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" };
const lien = (r) => <Link to={`/risques/${r.id}`} style={s.lien}>{r.reference}</Link>;

// Rapport trimestriel des risques au CA (M28-15), calculé par le serveur et exportable en Excel.
export default function Rapport() {
  const maintenant = new Date();
  const [choix, setChoix] = useState({ annee: maintenant.getFullYear(), trimestre: Math.floor(maintenant.getMonth() / 3) + 1 });
  const ressource = useDonnees("risques/rapport/", choix);
  const annees = [0, 1, 2, 3].map((ecart) => maintenant.getFullYear() + 1 - ecart);
  const [enCours, setEnCours] = useState(false);
  const exporter = () => {
    setEnCours(true);
    telecharger(`risques/rapport/export/?annee=${choix.annee}&trimestre=${choix.trimestre}`,
      `Risques_${choix.annee}_T${choix.trimestre}.xlsx`).finally(() => setEnCours(false));
  };

  return (
    <div>
      <Carte style={espace}>
        <div style={formLigne}>
          <label>Année<br />
            <Choix valeur={choix.annee} libelle="Année du rapport" options={annees.map((a) => [a, String(a)])}
              onChange={(annee) => setChoix({ ...choix, annee: Number(annee) })} />
          </label>
          <label>Trimestre<br />
            <Choix valeur={choix.trimestre} libelle="Trimestre du rapport" options={[1, 2, 3, 4].map((t) => [t, `T${t}`])}
              onChange={(trimestre) => setChoix({ ...choix, trimestre: Number(trimestre) })} />
          </label>
          <button style={s.btnSecondaire} onClick={exporter} disabled={enCours}>{enCours ? "Export…" : "Exporter en Excel"}</button>
        </div>
      </Carte>

      <Etat ressource={ressource}>
        {(r) => (
          <div>
            <p style={s.note}>
              Du {dateFr(r.debut)} au {dateFr(r.fin)}, état des risques au {dateFr(r.repere)}.
              Une ligne par sujet que le CA examine chaque trimestre.
            </p>
            <div style={grilleChiffres}>
              {["critique", "eleve", "modere", "faible"].map((n) => <Chiffre key={n} libelle={`Risques ${NIVEAUX[n].toLowerCase()}s`}>{r.synthese[n]}</Chiffre>)}
              <Chiffre libelle="Jamais évalués">{r.synthese.non_evalues}</Chiffre>
              <Chiffre libelle="Incidents du trimestre" note={`${fcfa(r.pertes)} FCFA de pertes`}>{r.incidents.length}</Chiffre>
              <Chiffre libelle="Recommandations mises en œuvre">{pct(r.recommandations.taux, 0)}</Chiffre>
            </div>

            <Carte titre="Risques élevés et critiques" style={espace}>
              <Tableau vide="Aucun risque élevé ou critique." colonnes={["Réf.", "Risque", "Catégorie", "Propriétaire", "Résiduel", "Escalade"]}
                lignes={r.principaux.map((e) => [lien(e), e.intitule, e.categorie, e.proprietaire || "—", <Cote key="c" cotation={e.residuel} />, e.escalade])} />
            </Carte>
            <div style={colonnes}>
              <Carte titre="Évolutions du trimestre">
                <Tableau vide="Aucun score n'a changé." colonnes={["Réf.", "Risque", "Avant", "Après", "Mouvement"]}
                  lignes={r.evolutions.map((m) => [lien(m), m.intitule, m.avant ?? "—", m.apres ?? "—", MOUVEMENTS[m.mouvement]])} />
              </Carte>
              <Carte titre="Hors appétence">
                <Tableau vide="Aucun risque au-delà des seuils tolérés." colonnes={["Réf.", "Risque", "Résiduel", "Seuil"]}
                  lignes={r.hors_appetence.map((e) => [lien(e), e.intitule, <Cote key="c" cotation={e.residuel} />, e.seuil])} />
              </Carte>
            </div>
            <Carte titre="Revues en retard" style={espace}>
              <Tableau vide="Toutes les revues sont à jour." colonnes={["Réf.", "Risque", "Propriétaire", "Dernière évaluation", "Revue prévue"]}
                lignes={r.revues_en_retard.map((e) => [lien(e), e.intitule, e.proprietaire || "—", dateFr(e.derniere_evaluation),
                  e.prochaine_revue ? dateFr(e.prochaine_revue) : "Jamais évalué"])} />
            </Carte>
            <Carte titre="Incidents du trimestre" style={espace}>
              <Tableau vide="Aucun incident ce trimestre." colonnes={["Date", "Incident", "Type", "Perte (FCFA)", "Statut"]}
                lignes={r.incidents.map((i) => [dateFr(i.date), i.quasi_incident ? `${i.titre} (quasi-incident)` : i.titre,
                  TYPES_INCIDENT[i.type], fcfa(i.perte), STATUTS_INCIDENT[i.statut]])} />
            </Carte>
            <div style={colonnes}>
              <Carte titre="Plans de traitement">
                <Tableau vide="" colonnes={["Statut", "Actions"]}
                  lignes={Object.entries(r.actions.par_statut).map(([code, nombre]) => [STATUTS_ACTION[code], nombre])} />
                <div style={{ marginTop: "12px" }}>
                  <Tableau vide="Aucune action en retard." colonnes={["Risque", "Action en retard", "Échéance"]}
                    lignes={r.actions.en_retard.map((a) => [a.risque, a.libelle, dateFr(a.echeance)])} />
                </div>
              </Carte>
              <Carte titre="Recommandations d'audit ouvertes">
                <Tableau vide="Aucune recommandation ouverte." colonnes={["Recommandation", "Source", "Échéance", "Statut"]}
                  lignes={r.recommandations.ouvertes.map((x) => [x.libelle, SOURCES[x.source], dateFr(x.echeance), STATUTS_RECO[x.statut]])} />
              </Carte>
            </div>
          </div>
        )}
      </Etat>
    </div>
  );
}
