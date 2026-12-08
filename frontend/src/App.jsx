import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/layout/Layout";
import Login from "./pages/auth/Login";
import Accueil from "./pages/accueil/Accueil";
import Dashboard from "./pages/dashboard/Dashboard";
import Beneficiaires from "./pages/beneficiaires/Beneficiaires";
import FicheBeneficiaire from "./pages/beneficiaires/FicheBeneficiaire";
import Programmes from "./pages/programmes/Programmes";
import DetailProgramme from "./pages/programmes/DetailProgramme";
import Inscriptions from "./pages/inscriptions/Inscriptions";
import DetailInscription from "./pages/inscriptions/DetailInscription";
import Financements from "./pages/financements/Financements";
import Documents from "./pages/documents/Documents";
import Suivi from "./pages/suivi/Suivi";
import Structures from "./pages/structures/Structures";
import Academy from "./pages/academy/Academy";
import Connecteurs from "./pages/connecteurs/Connecteurs";
import Equipe from "./pages/equipe/Equipe";
import PlanComptable from "./pages/comptabilite/PlanComptable";
import Ecritures from "./pages/comptabilite/Ecritures";
import Ecriture from "./pages/comptabilite/Ecriture";
import Editions from "./pages/comptabilite/Editions";
import Schemas from "./pages/comptabilite/Schemas";
import Etats from "./pages/comptabilite/Etats";
import Recettes from "./pages/finances/Recettes";
import Missions from "./pages/finances/Missions";
import Tresorerie from "./pages/finances/Tresorerie";
import Conductor from "./pages/conductor/Conductor";
import FicheJL from "./pages/conductor/FicheJL";
import FicheJP from "./pages/conductor/FicheJP";
import Gouvernance from "./pages/gouvernance/Gouvernance";
import Reunion from "./pages/gouvernance/Reunion";
import Plans from "./pages/planification/Plans";
import Plan from "./pages/planification/Plan";
import Projets from "./pages/projets/Projets";
import Projet from "./pages/projets/Projet";
import Risques from "./pages/risques/Risques";
import Risque from "./pages/risques/Risque";
import SuiviEvaluation from "./pages/suivi-evaluation/SuiviEvaluation";
import ProjetSE from "./pages/suivi-evaluation/ProjetSE";
import EvaluationSE from "./pages/suivi-evaluation/EvaluationSE";
import Inclusion from "./pages/inclusion/Inclusion";
import ProfilInclusion from "./pages/inclusion/ProfilInclusion";
import Membres from "./pages/membres/Membres";
import Membre from "./pages/membres/Membre";
import Dons from "./pages/dons/Dons";
import Don from "./pages/dons/Don";
import Donateur from "./pages/dons/Donateur";
import { Attestation, Lettre, Recu } from "./pages/dons/Documents";
import Benevoles from "./pages/benevoles/Benevoles";
import Benevole, { AttestationBenevole } from "./pages/benevoles/Benevole";
import Personnel from "./pages/personnel/Personnel";
import AgentPersonnel from "./pages/personnel/Agent";
import FeuilleTemps from "./pages/personnel/Feuille";
import Consultants from "./pages/consultants/Consultants";
import IntervenantConsultant from "./pages/consultants/Intervenant";
import MissionConsultant from "./pages/consultants/Mission";
import Propositions from "./pages/propositions/Propositions";
import PropositionFiche from "./pages/propositions/Proposition";
import ImpressionProposition from "./pages/propositions/Impression";
import Opportunites from "./pages/opportunites/Opportunites";
import OpportuniteFiche from "./pages/opportunites/Opportunite";
import Partenariats from "./pages/partenariats/Partenariats";
import PartenaireFiche from "./pages/partenariats/Partenaire";
import ConventionFiche from "./pages/partenariats/Convention";
import MesureImpact from "./pages/mesure-impact/MesureImpact";
import ProjetImpact from "./pages/mesure-impact/ProjetImpact";
import { FicheImpact, RapportImpact } from "./pages/mesure-impact/Impression";
import Ethique from "./pages/ethique/Ethique";
import AlerteEthique from "./pages/ethique/Alerte";
import { Signaler, SuiviSignalement } from "./pages/ethique/Signaler";
import Pilotage from "./pages/pilotage/Pilotage";
import RapportPilotage from "./pages/pilotage/Rapport";
import NotreImpact from "./pages/pilotage/NotreImpact";
import Logistique from "./pages/logistique/Logistique";
import FicheCourrier from "./pages/logistique/Courrier";
import FicheArchive from "./pages/logistique/Archives";
import FicheMissionLogistique from "./pages/logistique/Missions";
import Entites from "./pages/entites/Entites";
import EntiteFiche from "./pages/entites/Entite";
import Procedures from "./pages/workflows/Procedures";
import ProcedureFiche from "./pages/workflows/Procedure";
import DemandeCircuit from "./pages/workflows/Demande";
import ImpressionModele from "./pages/workflows/Impression";
import Requisitions from "./pages/finances/Requisitions";
import Requisition from "./pages/finances/Requisition";
import ImpressionDecaissement from "./pages/finances/Impression";
import Justifications from "./pages/finances/Justifications";
import FicheDepense from "./pages/finances/FicheDepense";
import EtatJustifications from "./pages/finances/EtatJustifications";
import Budgets from "./pages/finances/Budgets";
import Fournisseurs from "./pages/finances/Fournisseurs";
import Caisse from "./pages/finances/Caisse";
import Cockpit from "./pages/finances/Cockpit";
import Integrations from "./pages/portail/Integrations";
import { EspacePortail, PaiementsPortail, PortailLayout, PortailProtege } from "./pages/portail/Portail";
import { getUtilisateur } from "./services/authService";

function PrivateRoute({ children }) {
  const token = localStorage.getItem("access");
  if (!token) return <Navigate to="/login" replace />;
  // Compte du portail extranet (M24-04) : son espace, jamais les écrans internes
  if (getUtilisateur()?.portail) return <Navigate to="/portail" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      {/* Canal d'alerte public (M21) : sans connexion */}
      <Route path="/signaler" element={<Signaler />} />
      <Route path="/signaler/suivi" element={<SuiviSignalement />} />
      <Route path="/notre-impact" element={<NotreImpact />} />
      {/* Portail extranet (M24) : comptes reliés à une fiche de membre, bénévole, consultant, partenaire ou donateur */}
      <Route path="/portail" element={<PortailProtege><PortailLayout /></PortailProtege>}>
        <Route index element={<EspacePortail />} />
        <Route path="paiements" element={<PaiementsPortail />} />
      </Route>
      <Route
        path="/"
        element={
          <PrivateRoute>
            <Layout />
          </PrivateRoute>
        }
      >
        <Route index element={<Accueil />} />
        <Route path="impact" element={<Dashboard />} />
        <Route path="beneficiaires" element={<Beneficiaires />} />
        <Route path="programmes" element={<Programmes />} />
        <Route path="inscriptions" element={<Inscriptions />} />
        <Route path="inscriptions/:id" element={<DetailInscription />} />
        <Route path="beneficiaires/:id" element={<FicheBeneficiaire />} />
        <Route path="programmes/:id" element={<DetailProgramme />} />
        <Route path="financements" element={<Financements />} />
        <Route path="documents" element={<Documents />} />
        <Route path="suivi" element={<Suivi />} />
        <Route path="structures" element={<Structures />} />
        <Route path="academy" element={<Academy />} />
        <Route path="connecteurs" element={<Connecteurs />} />
        <Route path="equipe" element={<Equipe />} />
        <Route path="comptabilite/plan" element={<PlanComptable />} />
        <Route path="comptabilite/ecritures" element={<Ecritures />} />
        <Route path="comptabilite/ecritures/nouvelle" element={<Ecriture />} />
        <Route path="comptabilite/ecritures/:id" element={<Ecriture />} />
        <Route path="comptabilite/editions" element={<Editions />} />
        <Route path="comptabilite/schemas" element={<Schemas />} />
        <Route path="comptabilite/etats" element={<Etats />} />
        <Route path="finances/recettes" element={<Recettes />} />
        <Route path="finances/missions" element={<Missions />} />
        <Route path="finances/missions/:id" element={<Missions />} />
        <Route path="finances/tresorerie" element={<Tresorerie />} />
        <Route path="conductor" element={<Conductor />} />
        <Route path="conductor/jl/:id" element={<FicheJL />} />
        <Route path="conductor/jp/:id" element={<FicheJP />} />
        <Route path="gouvernance" element={<Gouvernance />} />
        <Route path="gouvernance/reunions/:id" element={<Reunion />} />
        <Route path="planification" element={<Plans />} />
        <Route path="planification/:id" element={<Plan />} />
        <Route path="projets" element={<Projets />} />
        <Route path="projets/:id" element={<Projet />} />
        <Route path="risques" element={<Risques />} />
        <Route path="risques/:id" element={<Risque />} />
        <Route path="suivi-evaluation" element={<SuiviEvaluation />} />
        <Route path="suivi-evaluation/projets/:id" element={<ProjetSE />} />
        <Route path="suivi-evaluation/evaluations/:id" element={<EvaluationSE />} />
        <Route path="inclusion" element={<Inclusion />} />
        <Route path="inclusion/beneficiaires/:id" element={<ProfilInclusion />} />
        <Route path="membres" element={<Membres />} />
        <Route path="membres/:id" element={<Membre />} />
        <Route path="dons" element={<Dons />} />
        <Route path="dons/:id" element={<Don />} />
        <Route path="dons/:id/recu" element={<Recu />} />
        <Route path="dons/:id/lettre" element={<Lettre />} />
        <Route path="dons/donateurs/:id" element={<Donateur />} />
        <Route path="dons/donateurs/:id/attestation/:annee" element={<Attestation />} />
        <Route path="benevoles" element={<Benevoles />} />
        <Route path="benevoles/:id" element={<Benevole />} />
        <Route path="benevoles/:id/attestation" element={<AttestationBenevole />} />
        <Route path="personnel" element={<Personnel />} />
        <Route path="personnel/:id" element={<AgentPersonnel />} />
        <Route path="personnel/feuilles/:id" element={<FeuilleTemps />} />
        <Route path="consultants" element={<Consultants />} />
        <Route path="consultants/intervenants/:id" element={<IntervenantConsultant />} />
        <Route path="consultants/missions/:id" element={<MissionConsultant />} />
        <Route path="propositions" element={<Propositions />} />
        <Route path="propositions/:id" element={<PropositionFiche />} />
        <Route path="propositions/:id/imprimer" element={<ImpressionProposition />} />
        <Route path="opportunites" element={<Opportunites />} />
        <Route path="opportunites/:id" element={<OpportuniteFiche />} />
        <Route path="partenariats" element={<Partenariats />} />
        <Route path="partenariats/partenaires/:id" element={<PartenaireFiche />} />
        <Route path="partenariats/conventions/:id" element={<ConventionFiche />} />
        <Route path="mesure-impact" element={<MesureImpact />} />
        <Route path="mesure-impact/projets/:id" element={<ProjetImpact />} />
        <Route path="mesure-impact/projets/:id/fiche" element={<FicheImpact />} />
        <Route path="mesure-impact/rapport/:annee" element={<RapportImpact />} />
        <Route path="ethique" element={<Ethique />} />
        <Route path="ethique/alertes/:id" element={<AlerteEthique />} />
        <Route path="pilotage" element={<Pilotage />} />
        <Route path="pilotage/rapports/:code" element={<RapportPilotage />} />
        <Route path="logistique" element={<Logistique />} />
        <Route path="logistique/courriers/:id" element={<FicheCourrier />} />
        <Route path="logistique/archives/:id" element={<FicheArchive />} />
        <Route path="logistique/missions/:id" element={<FicheMissionLogistique />} />
        <Route path="entites" element={<Entites />} />
        <Route path="entites/:id" element={<EntiteFiche />} />
        <Route path="procedures" element={<Procedures />} />
        <Route path="procedures/manuel/:code" element={<ProcedureFiche />} />
        <Route path="procedures/demandes/:id" element={<DemandeCircuit />} />
        <Route path="procedures/modeles/:id/imprimer" element={<ImpressionModele />} />
        <Route path="finances/requisitions" element={<Requisitions />} />
        <Route path="finances/requisitions/nouvelle" element={<Requisition />} />
        <Route path="finances/requisitions/:id" element={<Requisition />} />
        <Route path="finances/requisitions/:id/imprimer/:modele" element={<ImpressionDecaissement />} />
        <Route path="finances/budgets" element={<Budgets />} />
        <Route path="finances/fournisseurs" element={<Fournisseurs />} />
        <Route path="finances/caisse" element={<Caisse />} />
        <Route path="finances/cockpit" element={<Cockpit />} />
        <Route path="finances/justifications" element={<Justifications />} />
        <Route path="finances/justifications/:id" element={<FicheDepense />} />
        <Route path="finances/etat-justifications" element={<EtatJustifications />} />
        <Route path="integrations" element={<Integrations />} />
      </Route>
    </Routes>
  );
}