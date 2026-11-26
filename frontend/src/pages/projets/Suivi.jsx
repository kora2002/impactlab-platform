import { Barre, Carte, Pastille } from "../conductor/ui";
import { dateFr, texte } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { NIVEAU_STATUT, STATUTS, grilleChiffres, pourcent } from "./outils";
import { Chiffre, Tableau } from "./ui";

// Onglet « Suivi » (M11) : exécution physique, retards, indicateurs et tranches d'un projet, en lecture seule.
export default function Suivi({ projet }) {
  const { activites, finances } = projet;
  const terminees = activites.filter((activite) => activite.statut === "termine").length;
  const enRetard = activites.flatMap((activite) => [activite, ...activite.taches]).filter((travail) => travail.en_retard);
  const tranches = finances.conventions.flatMap((convention) =>
    convention.tranches.map((tranche) => ({ ...tranche, convention: convention.convention_ref || convention.bailleur })));
  const etat = (tranche) => {
    if (tranche.echue) return <Pastille niveau="rouge">Échue</Pastille>;
    return tranche.montant_recu >= tranche.montant_prevu ? <Pastille niveau="vert">Reçue</Pastille> : <Pastille>À venir</Pastille>;
  };
  const espace = { marginBottom: "1rem" };

  return (
    <div>
      <div style={grilleChiffres}>
        <Chiffre libelle="Exécution physique" note={<Barre taux={(projet.avancement || 0) / 100} />}>
          {pourcent(projet.avancement)}
        </Chiffre>
        <Chiffre libelle="Activités terminées">{terminees} / {activites.length}</Chiffre>
        <Chiffre libelle="Activités en retard">{projet.retards}</Chiffre>
        <Chiffre libelle="Reçu sur le financement acquis" note={`${fcfa(finances.recu)} / ${fcfa(finances.acquis)} FCFA`}>
          {finances.acquis ? pourcent((finances.recu / finances.acquis) * 100) : "—"}
        </Chiffre>
      </div>

      <Carte titre="Activités et tâches en retard" style={espace}>
        <Tableau vide="Aucun retard." colonnes={["Activité ou tâche", "Responsable", "Fin prévue", "Statut", "Avancement"]}
          lignes={enRetard.map((travail) => [
            travail.libelle, texte(travail.responsable_nom), dateFr(travail.date_fin),
            <Pastille niveau={NIVEAU_STATUT[travail.statut]}>{STATUTS[travail.statut]}</Pastille>,
            pourcent(travail.avancement),
          ])} />
      </Carte>

      <Carte titre="Indicateurs des actions rattachées" style={espace}>
        <Tableau vide="Le projet n'est rattaché à aucune action du plan, ou ses actions n'ont pas d'indicateur."
          colonnes={["Indicateur", "Action du plan", "Cible de la période (plan)", "Réalisé par le projet"]}
          lignes={projet.indicateurs.map((indicateur) => [
            indicateur.unite ? `${indicateur.libelle} (${indicateur.unite})` : indicateur.libelle,
            indicateur.action, texte(indicateur.cible_periode), texte(indicateur.realise),
          ])} />
      </Carte>

      <Carte titre="Tranches de financement (FCFA)">
        <Tableau vide="Aucune tranche planifiée."
          colonnes={["Convention", "Tranche", "Condition", "Prévue le", "Montant prévu", "Montant reçu", "État"]}
          lignes={tranches.map((tranche) => [
            tranche.convention, tranche.libelle, texte(tranche.condition), dateFr(tranche.date_prevue),
            fcfa(tranche.montant_prevu), fcfa(tranche.montant_recu), etat(tranche),
          ])} />
      </Carte>
    </div>
  );
}
