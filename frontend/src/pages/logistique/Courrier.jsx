import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { formLigne } from "../projets/outils";
import { Choix } from "../projets/ui";
import { StatutCourrier } from "./Logistique";
import { SECRETARIAT, useEnvoi } from "./outils";

// Fiche d'un courrier (M19-01) : imputation par le secrétariat, suite donnée par la personne chargée du traitement.
export default function FicheCourrier() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const courrier = useDonnees(`logistique/courriers/${id}/`);
  const secretariat = SECRETARIAT.includes(utilisateur?.role);
  const [erreur, envoyer] = useEnvoi(courrier.recharger);
  return (
    <div>
      <p style={s.note}><Link to="/logistique" style={s.lien}>Logistique</Link> · Courrier</p>
      <Etat ressource={courrier}>
        {(c) => {
          const ouvert = c.sens === "arrivee" && c.statut !== "traite";
          return (
            <>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{c.numero} <StatutCourrier c={c} /></h1>
                  <p style={s.sousTitre}>{c.sens_libelle} · {c.correspondant} · {c.objet}</p>
                </div>
                {c.a_fichier && <button type="button" style={s.btnSecondaire} onClick={() => telecharger(`logistique/courriers/${c.id}/fichier/`, `${c.numero}${c.fichier_extension}`)}>Ouvrir la numérisation</button>}
              </div>
              {erreur && <div style={s.erreur}>{erreur}</div>}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))", gap: "1rem" }}>
                <Carte titre="Enregistrement">
                  <Ligne libelle={c.sens === "arrivee" ? "Reçu le" : "Envoyé le"}>{dateFr(c.date)}</Ligne>
                  <Ligne libelle="Canal">{c.canal_libelle}</Ligne>
                  <Ligne libelle={c.sens === "arrivee" ? "Expéditeur" : "Destinataire"}>{c.correspondant}</Ligne>
                  <Ligne libelle="Référence de la lettre">{texte(c.reference)}</Ligne>
                  <Ligne libelle="Enregistré par">{texte(c.enregistre_par_nom)}</Ligne>
                  {c.en_reponse_a_numero && <Ligne libelle="En réponse à"><Link to={`/logistique/courriers/${c.en_reponse_a}`} style={s.lien}>{c.en_reponse_a_numero}</Link></Ligne>}
                  {c.reponses.length > 0 && <Ligne libelle="Réponses">{c.reponses.map((r) => `${r.numero} du ${dateFr(r.date)}`).join(", ")}</Ligne>}
                </Carte>
                {c.sens === "arrivee" && (
                  <Carte titre="Traitement">
                    <Ligne libelle="Imputé à">{texte(c.impute_a_nom)}{c.impute_le ? ` le ${dateFr(c.impute_le)}` : ""}</Ligne>
                    <Ligne libelle="Instructions">{texte(c.instructions)}</Ligne>
                    <Ligne libelle="Réponse attendue le">{dateFr(c.echeance)}</Ligne>
                    <Ligne libelle="Suite donnée">{texte(c.suite)}</Ligne>
                    {c.traite_le && <Ligne libelle="Traité le">{dateFr(c.traite_le)} par {texte(c.traite_par_nom)}</Ligne>}
                    {ouvert && secretariat && <Imputer c={c} envoyer={envoyer} />}
                    {ouvert && (secretariat || c.impute_a === utilisateur?.id) && <Traiter c={c} envoyer={envoyer} />}
                  </Carte>
                )}
              </div>
            </>
          );
        }}
      </Etat>
    </div>
  );
}

function Imputer({ c, envoyer }) {
  const comptes = useDonnees("logistique/comptes/");
  const [form, setForm] = useState({ impute_a: c.impute_a || "", instructions: c.instructions, echeance: c.echeance || "" });
  return (
    <form style={{ ...formLigne, marginTop: "12px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post(`logistique/courriers/${c.id}/imputer/`, form)); }}>
      <label>Imputer à<br /><Choix valeur={form.impute_a} vide="Choisir…" libelle="Personne chargée du traitement"
        options={(comptes.data || []).map((p) => [p.id, p.nom])} onChange={(impute_a) => setForm({ ...form, impute_a })} /></label>
      <label>Instructions<br /><input value={form.instructions} onChange={(e) => setForm({ ...form, instructions: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
      <label>Réponse attendue le<br /><input type="date" min={c.date} value={form.echeance} onChange={(e) => setForm({ ...form, echeance: e.target.value })} style={s.champ} /></label>
      <button type="submit" style={s.btnPrimaire}>{c.impute_a ? "Réimputer" : "Imputer"}</button>
    </form>
  );
}

function Traiter({ c, envoyer }) {
  const [suite, setSuite] = useState("");
  return (
    <form style={{ display: "grid", gap: "8px", marginTop: "12px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post(`logistique/courriers/${c.id}/traiter/`, { suite })); }}>
      <label style={{ fontSize: "13px" }}>Suite donnée<br /><textarea required rows={2} value={suite} onChange={(e) => setSuite(e.target.value)} style={{ ...s.champ, width: "100%" }}
        placeholder="Réponse faite, réunion tenue, dossier transmis…" /></label>
      <div><button type="submit" style={s.btnSecondaire}>Marquer traité</button></div>
      <div style={s.note}>Pour une réponse écrite, enregistrez plutôt le courrier départ « en réponse à » ce courrier : il sera marqué traité.</div>
    </form>
  );
}
