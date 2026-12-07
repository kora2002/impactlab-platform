import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { MODES, STATUTS_EVALUATION, TYPES_EVALUATION, note } from "./outils";

const VIDE = { projet: "", intitule: "", type: "finale", mode: "externe", evaluateur: "", date_debut: "" };

// Évaluations internes ou externes des projets (M25-10).
export default function Evaluations({ peutEcrire }) {
  const ressource = useDonnees("suivi-evaluation/evaluations/");
  return (
    <div>
      {peutEcrire && <NouvelleEvaluation />}
      <Carte>
        <Etat ressource={ressource}>
          {(evaluations) => (
            <Tableau vide="Aucune évaluation."
              colonnes={["Évaluation", "Projet", "Type", "Mode", "Évaluateur", "Début", "Statut", "Note"]}
              lignes={evaluations.map((e) => [
                <Link key="l" to={`/suivi-evaluation/evaluations/${e.id}`} style={s.lien}>{e.intitule}</Link>,
                e.projet_code, TYPES_EVALUATION[e.type], MODES[e.mode], texte(e.evaluateur), dateFr(e.date_debut),
                <Pastille key="s" niveau={e.statut === "cloturee" ? "vert" : ""}>{STATUTS_EVALUATION[e.statut]}</Pastille>,
                note(e.note),
              ])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function NouvelleEvaluation() {
  const navigate = useNavigate();
  const projets = useDonnees("projets/");
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const champ = (nom) => ({ valeur: form[nom], onChange: (valeur) => setForm({ ...form, [nom]: valeur }) });
  const creer = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("suivi-evaluation/evaluations/", { ...form, date_debut: form.date_debut || null })
      .then((res) => navigate(`/suivi-evaluation/evaluations/${res.data.id}`))
      .catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <Carte titre="Nouvelle évaluation" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        <label>Projet<br />
          <Choix {...champ("projet")} vide="Choisir…" libelle="Projet évalué" options={(projets.data || []).map((p) => [p.id, `${p.code} · ${p.intitule}`])} />
        </label>
        <label>Intitulé<br />
          <input required value={form.intitule} onChange={(e) => setForm({ ...form, intitule: e.target.value })}
            placeholder="Évaluation finale" style={{ ...s.champ, minWidth: "220px" }} />
        </label>
        <label>Type<br /><Choix {...champ("type")} libelle="Type d'évaluation" options={Object.entries(TYPES_EVALUATION)} /></label>
        <label>Mode<br /><Choix {...champ("mode")} libelle="Interne ou externe" options={Object.entries(MODES)} /></label>
        <label>Évaluateur<br />
          <input value={form.evaluateur} onChange={(e) => setForm({ ...form, evaluateur: e.target.value })} style={s.champ} />
        </label>
        <label>Début<br /><input type="date" value={form.date_debut} onChange={(e) => setForm({ ...form, date_debut: e.target.value })} style={s.champ} /></label>
        <button type="submit" style={s.btnPrimaire}>Créer et ouvrir la fiche</button>
      </form>
    </Carte>
  );
}
