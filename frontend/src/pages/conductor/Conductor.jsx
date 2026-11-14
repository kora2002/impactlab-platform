import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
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
        <label style={{ fontSize: "13px", color: "#555" }}>
          Round{" "}
          <select value={round} onChange={(e) => changer("round", e.target.value)} style={s.champ}>
            {(rounds.data?.rounds || []).map((nom) => <option key={nom}>{nom}</option>)}
          </select>
        </label>
      </div>

      <div style={styles.onglets} className="no-print" role="tablist">
        {ONGLETS.map(([code, libelle]) => (
          <button key={code} role="tab" aria-selected={code === onglet}
            onClick={() => changer("onglet", code)} style={styles.onglet(code === onglet)}>
            {libelle}
          </button>
        ))}
      </div>

      {rounds.chargement ? <div style={s.centre}>Chargement…</div>
        : rounds.erreur ? <div style={s.erreur}>{rounds.erreur}</div>
        : <Contenu key={round} round={round} peutEcrire={peutEcrire} />}
    </div>
  );
}

const styles = {
  onglets: { display: "flex", gap: "4px", borderBottom: "2px solid #e5e7eb", marginBottom: "1rem", flexWrap: "wrap" },
  onglet: (actif) => ({
    width: "auto", borderRadius: 0,
    padding: "9px 16px", fontSize: "13px", fontWeight: "600", background: "none", cursor: "pointer",
    color: actif ? "#042C53" : "#666", border: "none",
    borderBottom: actif ? "3px solid #0F6E56" : "3px solid transparent", marginBottom: "-2px",
  }),
};
