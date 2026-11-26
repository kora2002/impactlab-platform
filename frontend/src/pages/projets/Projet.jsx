import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/AuthContext";
import { Etat } from "../conductor/ui";
import { s, useDonnees } from "../conductor/outils";
import { ROLES_ECRITURE, messageErreur } from "../planification/outils";
import { PHASES, ROLES_FINANCES } from "./outils";
import { Choix } from "./ui";
import Fiche from "./Fiche";
import Activites from "./Activites";
import Suivi from "./Suivi";

const ONGLETS = [["fiche", "Fiche et financement"], ["activites", "Activités et tâches"], ["suivi", "Suivi"]];

// Page d'un projet : sa fiche et son financement, ses activités et tâches, son suivi d'exécution.
export default function Projet() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const peutEcrire = ROLES_ECRITURE.includes(utilisateur?.role);
  const ressource = useDonnees(`projets/${id}/`);
  const intervenants = useDonnees("projets/intervenants/");
  const [onglet, setOnglet] = useState("fiche");
  const [erreur, setErreur] = useState("");

  // Toute modification passe par ici : on envoie, puis on recharge la fiche recalculée. Résout à true si c'est passé.
  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { ressource.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };

  return (
    <Etat ressource={ressource}>
      {(projet) => {
        const outils = {
          projet, peutEcrire, envoyer,
          personnes: (intervenants.data || []).map((personne) => [personne.id, personne.nom]),
        };
        return (
          <div>
            <div style={{ marginBottom: "10px" }}><Link to="/projets" style={s.lien}>← Projets</Link></div>
            <div style={s.bandeau}>
              <div>
                <div style={{ fontWeight: "700", fontSize: "16px" }}>{projet.intitule}</div>
                <div style={{ fontSize: "12px", opacity: 0.85 }}>{projet.code} · {projet.programme_nom}</div>
              </div>
              <label style={{ fontSize: "13px" }}>
                Phase{" "}
                <Choix valeur={projet.phase} options={Object.entries(PHASES)} peutEcrire={peutEcrire} libelle="Phase du projet"
                  onChange={(phase) => envoyer(api.patch(`projets/${id}/`, { phase }))} />
              </label>
            </div>
            {erreur && <div style={s.erreur}>{erreur}</div>}

            <div style={{ display: "flex", gap: "8px", marginBottom: "1rem", flexWrap: "wrap" }}>
              {ONGLETS.map(([code, libelle]) => (
                <button key={code} onClick={() => setOnglet(code)} aria-pressed={onglet === code}
                  style={onglet === code ? s.btnPrimaire : s.btnSecondaire}>{libelle}</button>
              ))}
            </div>

            {onglet === "fiche" && <Fiche {...outils} peutFinancer={ROLES_FINANCES.includes(utilisateur?.role)} />}
            {onglet === "activites" && <Activites {...outils} />}
            {onglet === "suivi" && <Suivi projet={projet} />}
          </div>
        );
      }}
    </Etat>
  );
}
