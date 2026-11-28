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
import Requisitions from "./pages/finances/Requisitions";
import Requisition from "./pages/finances/Requisition";
import Budgets from "./pages/finances/Budgets";
import Fournisseurs from "./pages/finances/Fournisseurs";
import Caisse from "./pages/finances/Caisse";
import Cockpit from "./pages/finances/Cockpit";

function PrivateRoute({ children }) {
  const token = localStorage.getItem("access");
  if (!token) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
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
        <Route path="finances/requisitions" element={<Requisitions />} />
        <Route path="finances/requisitions/nouvelle" element={<Requisition />} />
        <Route path="finances/requisitions/:id" element={<Requisition />} />
        <Route path="finances/budgets" element={<Budgets />} />
        <Route path="finances/fournisseurs" element={<Fournisseurs />} />
        <Route path="finances/caisse" element={<Caisse />} />
        <Route path="finances/cockpit" element={<Cockpit />} />
      </Route>
    </Routes>
  );
}