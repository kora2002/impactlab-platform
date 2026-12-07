import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { Choix, Tableau } from "../projets/ui";
import {
  ETAPES_PLAN, ETATS_ECHEANCE, FREQUENCES, METHODES, ROLES_ECRITURE_SE, STATUTS_EVALUATION, STATUTS_PLAN, TEINTE_ETAT,
  TEINTE_PLAN, TYPES_EVALUATION, note,
} from "./outils";

const COLONNES_LIGNES = ["Indicateur", "Définition", "Méthode", "Source", "Fréquence", "Responsable", "Référence", "Cible", ""];

// Suivi-évaluation d'un projet : plan de S&E et son circuit de validation (M25-01), calendrier, évaluations.
export default function ProjetSE() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const peutEcrire = ROLES_ECRITURE_SE.includes(role);
  const ressource = useDonnees(`suivi-evaluation/projets/${id}/`);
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
      {(d) => {
        const plan = d.plan;
        const modifiable = peutEcrire && plan?.statut === "brouillon";
        return (
          <div>
            <div style={{ marginBottom: "10px" }}><Link to="/suivi-evaluation" style={s.lien}>← Suivi-évaluation</Link></div>
            <div style={s.bandeau}>
              <div>
                <div style={{ fontWeight: "700", fontSize: "16px" }}>{d.projet.code} · {d.projet.intitule}</div>
                <div style={{ fontSize: "12px", opacity: 0.85 }}>
                  Du {dateFr(d.projet.date_debut)} au {dateFr(d.projet.date_fin)} · budget {fcfa(d.projet.budget)} FCFA
                </div>
              </div>
              {plan && <Pastille niveau={TEINTE_PLAN[plan.statut]}>{STATUTS_PLAN[plan.statut]}</Pastille>}
            </div>
            {erreur && <div style={s.erreur}>{erreur}</div>}

            <Carte titre="Plan de suivi-évaluation" style={{ marginBottom: "1rem" }}>
              {!plan ? (
                <div>
                  <p style={s.note}>Ce projet n'a pas encore de plan de suivi-évaluation.</p>
                  {peutEcrire && (
                    <button style={s.btnPrimaire} onClick={() => envoyer(api.post("suivi-evaluation/plans/", { projet: d.projet.id }))}>
                      Créer le plan (budget S&E proposé : {fcfa(d.budget_propose)} FCFA)
                    </button>
                  )}
                </div>
              ) : (
                <div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "0 24px" }}>
                    <Ligne libelle="Budget de suivi-évaluation (FCFA)">
                      <Saisie key={plan.budget} valeur={plan.budget} largeur={140} afficher={fcfa} peutEcrire={peutEcrire}
                        libelle="Budget de suivi-évaluation" onSauve={(budget) => envoyer(api.patch(`suivi-evaluation/plans/${plan.id}/`, { budget: budget || 0 }))} />
                    </Ligne>
                    <Ligne libelle="Validé par le suivi-évaluation">{dateFr(plan.date_validation_se)}</Ligne>
                    <Ligne libelle="Validé par la Direction">{dateFr(plan.date_validation_de)}</Ligne>
                  </div>
                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", margin: "12px 0" }}>
                    {ETAPES_PLAN.filter(([, , depart, roles]) => depart.includes(plan.statut) && roles.includes(role)).map(([action, libelle]) => (
                      <button key={action} style={action === "renvoyer" ? s.btnSecondaire : s.btnPrimaire}
                        onClick={() => envoyer(api.post(`suivi-evaluation/plans/${plan.id}/${action}/`))}>{libelle}</button>
                    ))}
                    {modifiable && (
                      <button style={s.btnSecondaire} onClick={() => envoyer(api.post(`suivi-evaluation/plans/${plan.id}/generer-lignes/`))}>
                        Ajouter les indicateurs du projet
                      </button>
                    )}
                  </div>
                  {d.controles.length > 0 && (
                    <div style={s.avertissement}>
                      <strong>{d.controles.length} point(s) à compléter</strong>
                      {Object.entries(d.controles.reduce((parType, a) => ({ ...parType, [a.type]: [...(parType[a.type] || []), a.detail] }), {}))
                        .map(([type, details]) => <div key={type}>{type} : {details.join(", ")}</div>)}
                    </div>
                  )}
                  {!modifiable && plan.statut !== "brouillon" && (
                    <p style={s.note}>Le plan est en circuit de validation : renvoyez-le en brouillon pour modifier ses lignes.</p>
                  )}
                  <LignesPlan planId={plan.id} lignes={d.lignes} personnes={personnes} modifiable={modifiable} envoyer={envoyer} />
                </div>
              )}
            </Carte>

            <Carte titre="Calendrier d'évaluation" style={{ marginBottom: "1rem" }}>
              {peutEcrire && (
                <button style={{ ...s.btnSecondaire, marginBottom: "12px" }}
                  onClick={() => envoyer(api.post("suivi-evaluation/echeances/generer/", { projet: d.projet.id }))}>
                  {d.echeances.length ? "Compléter le calendrier" : "Générer le calendrier depuis les dates du projet"}
                </button>
              )}
              <Tableau vide="Aucune échéance." colonnes={["Échéance", "Prévue le", "Réalisée le", "État", "Commentaire"]}
                lignes={d.echeances.map((e) => {
                  const modifier = (champ) => (valeur) => envoyer(api.patch(`suivi-evaluation/echeances/${e.id}/`, { [champ]: valeur || (champ === "commentaire" ? "" : null) }));
                  return [
                    e.libelle,
                    <Saisie key={`p${e.date_prevue}`} type="date" valeur={e.date_prevue} largeur={140} afficher={dateFr} peutEcrire={peutEcrire}
                      libelle={`Date prévue — ${e.libelle}`} onSauve={(valeur) => valeur && modifier("date_prevue")(valeur)} />,
                    <Saisie key={`r${e.date_realisee}`} type="date" valeur={e.date_realisee} largeur={140} afficher={dateFr} peutEcrire={peutEcrire}
                      libelle={`Réalisée le — ${e.libelle}`} onSauve={modifier("date_realisee")} />,
                    <Pastille key="e" niveau={TEINTE_ETAT[e.etat]}>{ETATS_ECHEANCE[e.etat]}</Pastille>,
                    <Saisie key={`c${e.commentaire}`} type="text" valeur={e.commentaire} largeur={200} peutEcrire={peutEcrire}
                      libelle={`Commentaire — ${e.libelle}`} onSauve={modifier("commentaire")} />,
                  ];
                })} />
            </Carte>

            <Carte titre="Évaluations du projet">
              <Tableau vide="Aucune évaluation pour ce projet." colonnes={["Évaluation", "Type", "Statut", "Note"]}
                lignes={d.evaluations.map((e) => [
                  <Link key="l" to={`/suivi-evaluation/evaluations/${e.id}`} style={s.lien}>{e.intitule}</Link>,
                  TYPES_EVALUATION[e.type], STATUTS_EVALUATION[e.statut], note(e.note),
                ])} />
              <div style={{ ...s.note, marginTop: "8px" }}>
                Pour ajouter une évaluation : <Link to="/suivi-evaluation?onglet=evaluations" style={s.lien}>onglet Évaluations</Link>.
              </div>
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}

function LignesPlan({ planId, lignes, personnes, modifiable, envoyer }) {
  // shortcut: libellé saisi par la boîte native du navigateur, comme dans la MAB
  const ajouter = () => {
    const libelle = window.prompt("Libellé de l'indicateur propre au projet")?.trim();
    if (libelle) envoyer(api.post("suivi-evaluation/lignes/", { plan: planId, libelle }));
  };
  return (
    <div>
      <Tableau vide="Aucune ligne : ajoutez les indicateurs du projet." colonnes={COLONNES_LIGNES}
        lignes={lignes.map((l) => {
          const url = `suivi-evaluation/lignes/${l.id}/`;
          const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
          const texteLibre = (champ, libelle, largeur) => (
            <Saisie key={`${champ}${l[champ]}`} type="text" valeur={l[champ]} largeur={largeur} peutEcrire={modifiable}
              libelle={`${libelle} — ${l.libelle}`} onSauve={modifier(champ, "")} />
          );
          const nombre = (champ, libelle) => (
            <Saisie key={`${champ}${l[champ]}`} valeur={l[champ]} largeur={90} peutEcrire={modifiable}
              libelle={`${libelle} — ${l.libelle}`} onSauve={modifier(champ)} />
          );
          return [
            <span key="i" style={{ fontWeight: 600 }}>{l.libelle}</span>,
            texteLibre("definition", "Définition", 180),
            <Choix key="m" valeur={l.methode} vide="—" libelle={`Méthode — ${l.libelle}`} peutEcrire={modifiable}
              options={Object.entries(METHODES)} onChange={modifier("methode", "")} />,
            texteLibre("source", "Source", 150),
            <Choix key="f" valeur={l.frequence} vide="—" libelle={`Fréquence — ${l.libelle}`} peutEcrire={modifiable}
              options={Object.entries(FREQUENCES)} onChange={modifier("frequence", "")} />,
            <Choix key="r" valeur={l.responsable} vide="—" libelle={`Responsable — ${l.libelle}`} peutEcrire={modifiable}
              options={personnes} onChange={modifier("responsable")} />,
            nombre("valeur_reference", "Référence"),
            nombre("cible", "Cible"),
            modifiable && (
              <button key="x" style={btnLigne} onClick={() => {
                if (window.confirm(`Retirer « ${l.libelle} » du plan ?`)) envoyer(api.delete(url));
              }}>Retirer</button>
            ),
          ];
        })} />
      {modifiable && (
        <button style={{ ...s.btnSecondaire, marginTop: "12px" }} onClick={ajouter}>Ajouter un indicateur propre au projet</button>
      )}
    </div>
  );
}
