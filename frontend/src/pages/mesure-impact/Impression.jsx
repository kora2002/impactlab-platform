import { useParams } from "react-router-dom";
import { Etat } from "../conductor/ui";
import { dateFr, texte, useDonnees } from "../conductor/outils";
import { Document } from "../dons/Documents";
import { fcfa } from "../planification/outils";
import { Tableau } from "../projets/ui";
import { AJUSTEMENTS, METHODES, SCENARIOS, VAGUES, pourcent, ratio } from "./outils";

// Fiche d'impact d'un projet et rapport d'impact annuel, à imprimer (M26-09) ; la fiche sert aussi de dossier de vérification (M26-10).
const titre = { fontSize: "15px", fontWeight: 600, margin: "20px 0 8px" };

const Indicateurs = ({ points }) => (
  <Tableau vide="—" colonnes={["Vague", "Répondants", "Taux d'emploi", "Revenu moyen (FCFA)", "Entreprises actives", "Emplois créés"]}
    lignes={points.map((p) => [VAGUES[p.vague], p.effectif, pourcent(p.taux_emploi), fcfa(p.revenu_moyen), pourcent(p.taux_entreprises_actives), p.emplois_crees])} />
);

const Taux = ({ taux }) => (
  <Tableau vide="—" colonnes={["Vague", "Échues", "Répondues", "Taux de réponse", "Attrition"]}
    lignes={taux.map((t) => [VAGUES[t.vague], t.echues, t.repondues, pourcent(t.taux_reponse), pourcent(t.attrition)])} />
);

const Scenarios = ({ scenarios }) => (
  <Tableau vide="—" colonnes={["Scénario", "Valeur créée (FCFA)", "VAN (FCFA)", "ROI", "SROI", "Levier"]}
    lignes={scenarios.map((sc) => [SCENARIOS[sc.scenario], fcfa(sc.va), fcfa(sc.van), ratio(sc.roi), ratio(sc.sroi), ratio(sc.levier)])} />
);

export function FicheImpact() {
  const { id } = useParams();
  const ressource = useDonnees(`mesure-impact/projets/${id}/`);
  return (
    <Etat ressource={ressource}>
      {(d) => (
        <Document retour={`/mesure-impact/projets/${id}`} titre={`Fiche d'impact — ${d.projet.code}`}>
          <p>{d.projet.intitule}, programme {d.projet.programme}, du {dateFr(d.projet.date_debut)} au {dateFr(d.projet.date_fin)}.{" "}
            {d.effectifs.suivi} bénéficiaire(s) suivi(s), {d.effectifs.comparaison} en groupe de comparaison.</p>
          <div style={titre}>Suivi à 12, 24 et 36 mois</div>
          <Taux taux={d.taux} />
          <div style={{ marginTop: "8px" }}><Indicateurs points={d.courbes.ensemble || []} /></div>
          <div style={titre}>Coût complet et coût-efficacité</div>
          <p>Coût complet : {fcfa(d.cout.total)} FCFA, soit {fcfa(d.cout.directs)} de coûts directs, {fcfa(d.cout.structure)} de frais de structure
            ({Number(d.reglage.taux_structure)} %) et {fcfa(d.cout.nature)} de contributions en nature. Coût par bénéficiaire : {fcfa(d.ratios.par_beneficiaire)} FCFA ;
            par emploi créé : {fcfa(d.ratios.par_emploi_cree)} FCFA.</p>
          <div style={titre}>Hypothèses</div>
          <Tableau vide="—" colonnes={["Ajustement", "Valeur"]}
            lignes={[...AJUSTEMENTS.map(([cle, libelle]) => [libelle, Number(d.parametres[cle]).toLocaleString("fr-FR")]), ["Durée de l'impact (années)", d.parametres.duree]]} />
          <p style={{ whiteSpace: "pre-wrap", marginTop: "8px" }}>{texte(d.parametres.hypotheses)}</p>
          {d.parametres.methode_qualitative && <p>Méthode qualitative : {METHODES[d.parametres.methode_qualitative]}. {d.parametres.notes_qualitatives}</p>}
          <div style={titre}>Carte d'impact</div>
          <Tableau vide="—" colonnes={["Résultat", "Brute", "Nette", "Valeur de référence", "Source", "Valeur actuelle (FCFA)"]}
            lignes={d.carte.map((l) => [l.libelle, l.brute, l.nette.toLocaleString("fr-FR"), `${fcfa(l.valeur_unitaire)} FCFA ${l.unite}`,
              `${l.valeur_source} (${dateFr(l.date_source)})`, fcfa(l.va)])} />
          <div style={titre}>Retour sur investissement</div>
          <Scenarios scenarios={d.scenarios} />
        </Document>
      )}
    </Etat>
  );
}

export function RapportImpact() {
  const { annee } = useParams();
  const ressource = useDonnees("mesure-impact/rapport/", { annee });
  return (
    <Etat ressource={ressource}>
      {(r) => (
        <Document retour="/mesure-impact" titre={`Rapport d'impact ${r.annee}`}>
          <p>{r.beneficiaires_suivis} bénéficiaire(s) suivi(s) après leur sortie ; {r.projets.length} projet(s) avec une mesure d'impact.</p>
          <div style={titre}>Enquêtes prévues en {r.annee}</div>
          <Taux taux={r.taux} />
          <div style={{ marginTop: "8px" }}><Indicateurs points={r.indicateurs} /></div>
          <div style={titre}>Projets</div>
          <Tableau vide="—" colonnes={["Projet", "Coût complet (FCFA)", "Suivis", "Coût par bénéficiaire", "Valeur créée (FCFA)", "SROI"]}
            lignes={r.projets.map((p) => [p.code, fcfa(p.cout), p.beneficiaires, fcfa(p.par_beneficiaire), fcfa(p.va), ratio(p.sroi)])} />
          {[["Par programme", r.programmes], ["Par axe stratégique", r.axes]].map(([libelle, lignes]) => (
            <div key={libelle}>
              <div style={titre}>{libelle}</div>
              <Tableau vide="—" colonnes={["", "Projets", "Coût complet (FCFA)", "Valeur créée (FCFA)", "SROI"]}
                lignes={lignes.map((g) => [g.nom, g.projets, fcfa(g.cout), fcfa(g.va), ratio(g.sroi)])} />
            </div>
          ))}
        </Document>
      )}
    </Etat>
  );
}
