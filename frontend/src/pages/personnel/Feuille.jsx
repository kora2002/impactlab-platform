import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { heures } from "../benevoles/outils";
import { Statut } from "./Personnel";
import { STATUTS_FEUILLE, moisFr } from "./outils";

// Feuille de temps mensuelle d'un agent (M15) : heures par projet, soumission, décision du supérieur, coût imputé.
export default function Feuille() {
  const { id } = useParams();
  const navigate = useNavigate();
  const ressource = useDonnees(`personnel/feuilles/${id}/`);
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const [note, setNote] = useState("");
  const envoyer = (requete, succes) => requete
    .then(() => { setMessage({ erreur: "", succes }); ressource.recharger(); return true; })
    .catch((err) => { setMessage({ erreur: messageErreur(err), succes: "" }); return false; });
  const supprimer = () => api.delete(`personnel/feuilles/${id}/`).then(() => navigate("/personnel?onglet=feuilles"))
    .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  return (
    <div>
      <Link to="/personnel?onglet=feuilles" style={s.lien}>← Feuilles de temps</Link>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      <Etat ressource={ressource}>
        {(f) => {
          const gestion = f.taux_charges !== null;
          return (
            <div>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>Feuille de temps de {f.agent_nom}</h1>
                  <p style={s.sousTitre}>{moisFr(f.mois)} · <Statut statut={f.statut} libelles={STATUTS_FEUILLE} /></p>
                </div>
              </div>
              {f.statut === "rejetee" && <div style={s.avertissement}>Rejetée : {f.note}. Corrigez les lignes puis soumettez à nouveau.</div>}
              {f.statut === "validee" && <div style={s.succes}>Validée le {dateFr(f.validee_le)}.</div>}
              <Carte titre="Heures par projet" style={{ marginBottom: "1rem" }}>
                {f.peut_modifier && <AjoutLigne feuille={f.id} envoyer={envoyer} />}
                <Tableau vide="Aucune heure saisie." colonnes={["Projet", "Activité", "Heures", ...(gestion ? ["Coût imputé (FCFA)"] : []), ""]}
                  lignes={f.lignes.map((l) => [l.projet_code || "Hors projet", texte(l.activite_libelle), heures(l.heures), ...(gestion ? [l.cout === null ? "—" : fcfa(l.cout)] : []),
                    f.peut_modifier && <button key="x" style={btnLigne} onClick={() => envoyer(api.delete(`personnel/lignes/${l.id}/`), "Ligne supprimée.")}>Supprimer</button>])} />
                <p style={{ fontSize: "14px", marginTop: "10px" }}>Total : <strong>{heures(f.heures)}</strong>
                  {gestion && (f.cout === null
                    ? <span style={{ color: "#A3261B" }}> · aucun contrat ce mois-ci : coût non imputé</span>
                    : <> · coût du mois <strong>{fcfa(f.cout)} FCFA</strong> (charges patronales {f.taux_charges} %)</>)}
                </p>
              </Carte>
              {f.peut_modifier && (
                <div style={{ display: "flex", gap: "8px", marginBottom: "1rem" }}>
                  <button style={s.btnPrimaire} onClick={() => envoyer(api.post(`personnel/feuilles/${id}/soumettre/`), "Feuille soumise au supérieur.")}>Soumettre</button>
                  <button style={s.btnSecondaire} onClick={supprimer}>Supprimer la feuille</button>
                </div>
              )}
              {f.peut_decider && f.statut === "soumise" && (
                <Carte titre="Décision">
                  <div style={{ ...formLigne, alignItems: "flex-end" }}>
                    <label>Motif (obligatoire pour un rejet)<br /><input value={note} onChange={(e) => setNote(e.target.value)} style={{ ...s.champ, minWidth: "260px" }} /></label>
                    <button style={s.btnPrimaire} onClick={() => envoyer(api.post(`personnel/feuilles/${id}/valider/`), "Feuille validée.")}>Valider</button>
                    <button style={s.btnSecondaire} onClick={() => envoyer(api.post(`personnel/feuilles/${id}/rejeter/`, { note }), "Feuille rejetée.")}>Rejeter</button>
                  </div>
                </Carte>
              )}
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

function AjoutLigne({ feuille, envoyer }) {
  const projets = useDonnees("personnel/projets/");
  const vide = { projet: "", activite: "", heures: "" };
  const [form, setForm] = useState(vide);
  const activites = (projets.data || []).find((p) => String(p.id) === String(form.projet))?.activites || [];
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("personnel/lignes/", { feuille, projet: form.projet || null, activite: form.activite || null, heures: form.heures }), "Ligne ajoutée.")
      .then((ok) => { if (ok) setForm(vide); });
  };
  return (
    <form onSubmit={ajouter} style={{ ...formLigne, marginBottom: "12px" }}>
      <label>Projet<br /><Choix valeur={form.projet} vide="Hors projet" libelle="Projet" options={(projets.data || []).map((p) => [p.id, p.code])}
        onChange={(projet) => setForm({ ...form, projet, activite: "" })} /></label>
      <label>Activité<br /><Choix valeur={form.activite} vide={form.projet ? "Toutes" : "—"} libelle="Activité" options={activites.map((a) => [a.id, a.libelle])}
        onChange={(activite) => setForm({ ...form, activite })} /></label>
      <label>Heures du mois<br /><input type="number" required min="0.25" max="744" step="0.25" value={form.heures}
        onChange={(e) => setForm({ ...form, heures: e.target.value })} style={{ ...s.champ, width: "100px" }} /></label>
      <button type="submit" style={s.btnPrimaire}>Ajouter</button>
    </form>
  );
}
