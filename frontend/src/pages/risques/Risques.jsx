import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { s } from "../conductor/outils";
import { ROLES_ECRITURE } from "../planification/outils";
import Cartographie from "./Cartographie";
import Registre from "./Registre";
import Incidents from "./Incidents";
import Recommandations from "./Recommandations";
import Rapport from "./Rapport";
import Politique from "./Politique";

const ONGLETS = [
  { id: "carte", libelle: "Cartographie", Contenu: Cartographie },
  { id: "registre", libelle: "Registre", Contenu: Registre },
  { id: "incidents", libelle: "Incidents", Contenu: Incidents },
  { id: "recommandations", libelle: "Recommandations d'audit", Contenu: Recommandations },
  { id: "rapport", libelle: "Rapport au CA", Contenu: Rapport },
  { id: "politique", libelle: "Politique", Contenu: Politique },
];

// Gestion des risques (IMPACT'LAB 360, module M28). L'onglet vit dans l'adresse.
export default function Risques() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((onglet) => onglet.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Gestion des risques</h1>
          <p style={s.sousTitre}>Registre, cartographie 5 × 5, incidents, recommandations d'audit et rapport trimestriel au CA</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })}
          label="Rubriques de la gestion des risques" />
      </div>
      <Contenu peutEcrire={ROLES_ECRITURE.includes(role)} estDirection={role === "direction"} />
    </div>
  );
}
