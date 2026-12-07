import { useState } from "react";
import { Link } from "react-router-dom";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { ETATS_ECHEANCE, TEINTE_ETAT } from "./outils";

// Calendrier d'évaluation de tous les projets ; les dates se modifient depuis la page de chaque projet.
export default function Calendrier() {
  const ressource = useDonnees("suivi-evaluation/echeances/");
  const [etat, setEtat] = useState("");

  return (
    <Carte>
      <div style={{ ...formLigne, marginBottom: "12px" }}>
        <label>État<br />
          <Choix valeur={etat} vide="Tous" libelle="Filtrer par état" onChange={setEtat} options={Object.entries(ETATS_ECHEANCE)} />
        </label>
      </div>
      <Etat ressource={ressource}>
        {(echeances) => (
          <Tableau vide="Aucune échéance : générez le calendrier depuis la page d'un projet."
            colonnes={["Date prévue", "Projet", "Échéance", "État", "Réalisée le"]}
            lignes={echeances.filter((e) => !etat || e.etat === etat).map((e) => [
              dateFr(e.date_prevue),
              <Link key="p" to={`/suivi-evaluation/projets/${e.projet}`} style={s.lien}>{e.projet_code}</Link>,
              e.libelle,
              <Pastille key="e" niveau={TEINTE_ETAT[e.etat]}>{ETATS_ECHEANCE[e.etat]}</Pastille>,
              dateFr(e.date_realisee),
            ])} />
        )}
      </Etat>
    </Carte>
  );
}
