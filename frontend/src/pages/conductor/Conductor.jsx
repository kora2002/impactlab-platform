import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { s, useDonnees } from "./outils";
import Synthese from "./Synthese";
import ClassementJL from "./ClassementJL";
import JeunesPairs from "./JeunesPairs";
import Alertes from "./Alertes";
import Historique from "./Historique";
import ImportConductor from "./ImportConductor";

const ONGLETS = [
  ["synthese",   "Synthèse",       Synthese],
  ["jl",         "Jeunes Leaders", ClassementJL],
  ["jp",         "Jeunes Pairs",   JeunesPairs],
  ["alertes",    "Alertes",        Alertes],
  ["historique", "Historique",     Historique],
  ["import",     "Import",         ImportConductor],
];

// L'onglet et le Round vivent dans l'adresse : le retour depuis une fiche ramène au bon endroit.
export default function Conductor() {
  const { utilisateur } = useAuth();
  const [params, setParams] = useSearchParams();
  const rounds = useDonnees("conductor/rounds/");

  const onglet = params.get("onglet") || "synthese";
  const round = params.get("round") || rounds.data?.courant || "";
  const peutEcrire = ["direction", "merl"].includes(utilisateur?.role);
  const Contenu = (ONGLETS.find(([code]) => code === onglet) || ONGLETS[0])[2];

  const changer = (cle, valeur) => {
    const suivants = new URLSearchParams(params);
    suivants.set(cle, valeur);
    setParams(suivants);
  };

  return (
    <div>
      <div style={s.entete} className="no-print">
        <div>
          <h1 style={s.titre}>Suivi DOT Conductor</h1>
          <p style={s.sousTitre}>Suivi-évaluation du Round : indicateurs, fiches par personne, alertes</p>
        </div>
        <label style={{ fontSize: "13px", color: "#71717A" }}>
          Round{" "}
          <select value={round} onChange={(e) => changer("round", e.target.value)} style={s.champ}>
            {(rounds.data?.rounds || []).map((nom) => <option key={nom}>{nom}</option>)}
          </select>
        </label>
      </div>

      <div className="no-print" style={{ marginBottom: "1rem" }}>
        <Onglets label="Rubriques du suivi Conductor" actif={onglet} onChange={(code) => changer("onglet", code)}
          onglets={ONGLETS.map(([id, libelle]) => ({ id, libelle }))} />
      </div>

      {rounds.chargement ? <div style={s.centre}>Chargement…</div>
        : rounds.erreur ? <div style={s.erreur}>{rounds.erreur}</div>
        : <Contenu key={round} round={round} peutEcrire={peutEcrire} />}
    </div>
  );
}
