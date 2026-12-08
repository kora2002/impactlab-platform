import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { s, texte, useDonnees } from "../conductor/outils";
import { ROLES_ECRITURE, fcfa, messageErreur } from "../planification/outils";
import { PHASES, TYPES_FINANCEMENT, formLigne } from "./outils";
import { Avancement, Choix } from "./ui";

const VIDE = { programme: "", intitule: "", type_financement: "bailleur", date_debut: "", date_fin: "", budget: "", chef_projet: "" };
const COLONNES = ["Code", "Intitulé", "Programme", "Phase", "Chef de projet", "Avancement", "Retards", "Reçu / acquis (FCFA)"];

// Portefeuille des projets (IMPACT'LAB 360, module M09)
export default function Projets() {
  const { utilisateur } = useAuth();
  const peutEcrire = ROLES_ECRITURE.includes(utilisateur?.role);
  const ressource = useDonnees("projets/");
  const programmes = useDonnees("programmes/");
  const intervenants = useDonnees("projets/intervenants/");
  const entites = useDonnees("entites/"); // M22 : filtre par entité (siège ou représentation)
  const [entite, setEntite] = useState("");
  // Une entité montre aussi les projets de ses antennes et sous-entités, comme le cloisonnement (M22-04)
  const sousEntites = (id) => [id, ...(entites.data || []).filter((x) => String(x.parent) === id).flatMap((x) => sousEntites(String(x.id)))];
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");

  const creer = (e) => {
    e.preventDefault();
    setErreur("");
    // les champs facultatifs laissés vides partent à null (ou 0 pour le budget)
    const corps = { ...form, budget: form.budget || 0, date_fin: form.date_fin || null, chef_projet: form.chef_projet || null };
    api.post("projets/", corps)
      .then(() => { setForm(VIDE); ressource.recharger(); })
      .catch((err) => setErreur(messageErreur(err)));
  };
  const champ = (nom, requis = true) => ({
    value: form[nom], required: requis, onChange: (e) => setForm({ ...form, [nom]: e.target.value }),
  });

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Projets</h1>
          <p style={s.sousTitre}>Portefeuille des projets : activités, financement et suivi d'exécution</p>
        </div>
      </div>

      {peutEcrire && (
        <Carte titre="Nouveau projet" style={{ marginBottom: "1rem" }}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <form onSubmit={creer} style={formLigne}>
            <label>Programme<br />
              <select {...champ("programme")} style={s.champ}>
                <option value="">Choisir…</option>
                {(programmes.data || []).map((programme) => <option key={programme.id} value={programme.id}>{programme.nom}</option>)}
              </select>
            </label>
            <label>Intitulé<br /><input {...champ("intitule")} style={{ ...s.champ, minWidth: "240px" }} /></label>
            <label>Financement<br />
              <select {...champ("type_financement")} style={s.champ}>
                {Object.entries(TYPES_FINANCEMENT).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
              </select>
            </label>
            <label>Début<br /><input {...champ("date_debut")} type="date" style={s.champ} /></label>
            <label>Fin prévue<br /><input {...champ("date_fin", false)} type="date" style={s.champ} /></label>
            <label>Budget (FCFA)<br /><input {...champ("budget", false)} type="number" min="0" style={{ ...s.champ, width: "140px" }} /></label>
            <label>Chef de projet<br />
              <select {...champ("chef_projet", false)} style={s.champ}>
                <option value="">—</option>
                {(intervenants.data || []).map((personne) => <option key={personne.id} value={personne.id}>{personne.nom}</option>)}
              </select>
            </label>
            <button type="submit" style={s.btnPrimaire}>Créer le projet</button>
          </form>
          <div style={{ ...s.note, marginTop: "8px" }}>Le code IL-GDC-[PROGRAMME]-[ANNÉE]-[N°] est attribué à la création.</div>
        </Carte>
      )}

      {(entites.data || []).length > 0 && <div style={{ marginBottom: "10px" }}><Choix valeur={entite} vide="Toutes les entités" libelle="Filtrer les projets par entité" options={[...entites.data.map((e) => [e.id, e.nom]), ["aucune", "Non rattachés"]]} onChange={setEntite} /></div>}
      <Etat ressource={ressource}>
        {(tous) => { const ids = sousEntites(entite); const projets = tous.filter((p) => !entite || (entite === "aucune" ? !p.entite : ids.includes(String(p.entite)))); return (
          <Carte titre={`${projets.length} projet(s)`}>
            {projets.length === 0 ? <div style={s.centre}>Aucun projet pour l'instant.</div> : (
              <div style={{ overflowX: "auto" }}>
                <table style={s.table}>
                  <thead>
                    <tr>{COLONNES.map((colonne) => <th key={colonne} style={s.th}>{colonne}</th>)}</tr>
                  </thead>
                  <tbody>
                    {projets.map((projet) => (
                      <tr key={projet.id}>
                        <td style={{ ...s.td, whiteSpace: "nowrap" }}><Link to={`/projets/${projet.id}`} style={s.lien}>{projet.code}</Link></td>
                        <td style={s.td}>{projet.intitule}</td>
                        <td style={s.td}>{projet.programme_nom}</td>
                        <td style={s.td}>{PHASES[projet.phase]}</td>
                        <td style={s.td}>{texte(projet.chef_projet_nom)}</td>
                        <td style={s.td}><Avancement valeur={projet.avancement} /></td>
                        <td style={s.td}>{projet.retards ? <Pastille niveau="rouge">{projet.retards} en retard</Pastille> : "—"}</td>
                        <td style={{ ...s.td, whiteSpace: "nowrap" }}>{fcfa(projet.recu)} / {fcfa(projet.acquis)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Carte>
        ); }}
      </Etat>

      {utilisateur?.role === "direction" && <Intervenants ressource={intervenants} />}
    </div>
  );
}

// Formulaire d'administration : la liste où l'on choisit les chefs de projet et les responsables.
function Intervenants({ ressource }) {
  const [form, setForm] = useState({ nom: "", fonction: "" });
  const [erreur, setErreur] = useState("");

  const ajouter = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("projets/intervenants/", form)
      .then(() => { setForm({ nom: "", fonction: "" }); ressource.recharger(); })
      .catch((err) => setErreur(messageErreur(err)));
  };
  const champ = (nom) => ({ value: form[nom], onChange: (e) => setForm({ ...form, [nom]: e.target.value }) });
  const noms = (ressource.data || []).map((personne) => (personne.fonction ? `${personne.nom} (${personne.fonction})` : personne.nom));

  return (
    <Carte titre="Intervenants : chefs de projet et responsables" style={{ marginTop: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <div style={{ fontSize: "13px", color: "#3F3F46", marginBottom: "10px" }}>
        {noms.join(" · ") || "Aucun intervenant pour l'instant."}
      </div>
      <form onSubmit={ajouter} style={formLigne}>
        <label>Nom<br /><input {...champ("nom")} required style={{ ...s.champ, minWidth: "200px" }} /></label>
        <label>Fonction<br /><input {...champ("fonction")} placeholder="Chargée de projet" style={s.champ} /></label>
        <button type="submit" style={s.btnSecondaire}>Ajouter l'intervenant</button>
      </form>
    </Carte>
  );
}
