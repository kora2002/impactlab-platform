import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { heures } from "../benevoles/outils";
import { ABSENCES, SEXES, STATUTS_FEUILLE, TEINTE, jours, moisFr, nomComplet } from "./outils";

const ROUGE = { color: "#A3261B", fontWeight: 600 };
const ONGLETS = [
  { id: "agents", libelle: "Agents", Contenu: Agents },
  { id: "feuilles", libelle: "Feuilles de temps", Contenu: Feuilles },
  { id: "absences", libelle: "Congés et absences", Contenu: Absences },
  { id: "imputation", libelle: "Imputation", Contenu: Imputation, gestion: true },
];
export const Statut = ({ statut, libelles }) => <Pastille niveau={TEINTE[statut]}>{libelles[statut]}</Pastille>;
export const Solde = ({ valeur }) => <span style={valeur < 0 ? ROUGE : undefined}>{jours(valeur)}</span>;
const moisCourant = () => aujourdHui().slice(0, 7);

// Personnel (IMPACT'LAB 360, module M15). L'onglet vit dans l'adresse ; « moi » dit ce que le compte peut faire.
export default function Personnel() {
  const [params, setParams] = useSearchParams();
  const moi = useDonnees("personnel/moi/");
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Personnel</h1>
          <p style={s.sousTitre}>Dossier du personnel, feuilles de temps imputées aux projets, congés et absences</p>
        </div>
      </div>
      <Etat ressource={moi}>
        {(m) => {
          const onglets = ONGLETS.filter((o) => !o.gestion || m.gestion);
          const actif = onglets.find((o) => o.id === params.get("onglet")) || onglets[0];
          const { Contenu } = actif;
          return (
            <div>
              <div style={{ marginBottom: "1rem" }}>
                <Onglets onglets={onglets} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques du personnel" />
              </div>
              {!m.agent && !m.gestion && <div style={s.avertissement}>Votre compte n'est relié à aucun dossier du personnel : demandez à la direction de le relier.</div>}
              <Contenu moi={m} />
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

const VIDE = { nom: "", prenom: "", sexe: "", date_entree: aujourdHui(), entite: "Siège", superieur: "" };

function Agents({ moi }) {
  const navigate = useNavigate();
  const ressource = useDonnees("personnel/agents/");
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  const creer = (e) => {
    e.preventDefault();
    api.post("personnel/agents/", { ...form, superieur: form.superieur || null })
      .then((res) => navigate(`/personnel/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const nom = (a) => (moi.gestion || moi.agent === a.id ? <Link key="a" to={`/personnel/${a.id}`} style={s.lien}>{nomComplet(a)}</Link> : nomComplet(a));
  return (
    <div>
      {moi.direction && (
        <Carte titre="Nouvel agent" style={{ marginBottom: "1rem" }}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <form onSubmit={creer} style={formLigne}>
            <label>Nom<br /><input required value={form.nom} onChange={champ("nom")} style={s.champ} /></label>
            <label>Prénom<br /><input value={form.prenom} onChange={champ("prenom")} style={s.champ} /></label>
            <label>Sexe<br /><Choix valeur={form.sexe} vide="—" libelle="Sexe" options={Object.entries(SEXES)} onChange={(sexe) => setForm({ ...form, sexe })} /></label>
            <label>Entrée le<br /><input type="date" required value={form.date_entree} onChange={champ("date_entree")} style={s.champ} /></label>
            <label>Entité<br /><input required value={form.entite} onChange={champ("entite")} style={s.champ} /></label>
            <label>Supérieur<br /><Choix valeur={form.superieur} vide="Aucun" libelle="Supérieur" options={(ressource.data || []).map((a) => [a.id, nomComplet(a)])}
              onChange={(superieur) => setForm({ ...form, superieur })} /></label>
            <button type="submit" style={s.btnPrimaire}>Créer</button>
          </form>
          <div style={{ ...s.note, marginTop: "8px" }}>Contrat, salaire, pièces et compte utilisateur se renseignent ensuite sur la fiche.</div>
        </Carte>
      )}
      <Carte>
        <Etat ressource={ressource}>
          {(agents) => (
            <Tableau vide="Aucun agent." colonnes={["Matricule", "Agent", "Poste", "Contrat", "Entité", "Supérieur", "Solde de congés"]}
              lignes={agents.map((a) => [a.matricule, nom(a), a.date_sortie ? `Sorti le ${dateFr(a.date_sortie)}` : texte(a.poste), texte(a.type_contrat),
                a.entite, texte(a.superieur_nom), <Solde key="s" valeur={a.solde} />])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function Feuilles({ moi }) {
  const navigate = useNavigate();
  const [mois, setMois] = useState(moisCourant());
  const ressource = useDonnees("personnel/feuilles/", { mois });
  const agents = useDonnees("personnel/agents/");
  const [agent, setAgent] = useState("");
  const [erreur, setErreur] = useState("");
  const ouvrir = (id) => api.post("personnel/feuilles/", { agent: id, mois: `${mois}-01` })
    .then((res) => navigate(`/personnel/feuilles/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  const feuilles = ressource.data || [];
  const sienne = feuilles.find((f) => f.agent === moi.agent);
  const sansFeuille = (agents.data || []).filter((a) => !a.date_sortie && !feuilles.some((f) => f.agent === a.id));
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte style={{ marginBottom: "1rem" }}>
        <div style={{ ...formLigne, alignItems: "flex-end" }}>
          <label>Mois<br /><input type="month" value={mois} onChange={(e) => e.target.value && setMois(e.target.value)} style={s.champ} /></label>
          {moi.agent && (sienne
            ? <Link to={`/personnel/feuilles/${sienne.id}`} style={s.btnSecondaire}>Ouvrir ma feuille</Link>
            : <button type="button" style={s.btnPrimaire} onClick={() => ouvrir(moi.agent)}>Ouvrir ma feuille de {moisFr(mois)}</button>)}
          {moi.direction && (
            <>
              <label>Pour un agent<br /><Choix valeur={agent} vide="Choisir…" libelle="Agent" options={sansFeuille.map((a) => [a.id, nomComplet(a)])} onChange={setAgent} /></label>
              <button type="button" style={s.btnSecondaire} disabled={!agent} onClick={() => ouvrir(agent)}>Ouvrir sa feuille</button>
            </>
          )}
        </div>
        <div style={{ ...s.note, marginTop: "8px" }}>Une feuille par agent et par mois : les heures par projet, soumises puis validées par le supérieur, répartissent le coût salarial entre les projets.</div>
      </Carte>
      <Carte titre={`Feuilles de ${moisFr(mois)}`}>
        <Etat ressource={ressource}>
          {(liste) => (
            <div>
              <Tableau vide="Aucune feuille ce mois-ci." colonnes={["Agent", "Statut", "Heures", ""]}
                lignes={liste.map((f) => [f.agent_nom, <Statut key="s" statut={f.statut} libelles={STATUTS_FEUILLE} />, heures(f.heures),
                  <Link key="o" to={`/personnel/feuilles/${f.id}`} style={s.lien}>Ouvrir</Link>])} />
              {sansFeuille.length > 0 && <div style={{ ...s.note, marginTop: "8px" }}>Sans feuille ce mois-ci : {sansFeuille.map(nomComplet).join(", ")}.</div>}
            </div>
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function Absences({ moi }) {
  const [mois, setMois] = useState(moisCourant());
  const absences = useDonnees("personnel/absences/");
  const calendrier = useDonnees("personnel/calendrier/", { mois });
  const agents = useDonnees("personnel/agents/");
  const vide = { agent: moi.agent || "", type: "conge", debut: aujourdHui(), fin: aujourdHui(), motif: "" };
  const [form, setForm] = useState(vide);
  const [fichier, setFichier] = useState(null);
  const [notes, setNotes] = useState({});
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const envoyer = (requete, succes) => requete
    .then(() => { setMessage({ erreur: "", succes }); absences.recharger(); calendrier.recharger(); return true; })
    .catch((err) => { setMessage({ erreur: messageErreur(err), succes: "" }); return false; });
  const demander = (e) => {
    e.preventDefault();
    const formulaire = e.target;
    const corps = new FormData();
    Object.entries(form).forEach(([cle, valeur]) => corps.append(cle, valeur));
    if (fichier) corps.append("justificatif", fichier);
    envoyer(api.post("personnel/absences/", corps), "Demande enregistrée.").then((ok) => { if (ok) { setForm(vide); setFichier(null); formulaire.reset(); } });
  };
  const decider = (a, action, succes) => envoyer(api.post(`personnel/absences/${a.id}/${action}/`, { note: notes[a.id] || "" }), succes);
  const enAttente = (absences.data || []).filter((a) => a.statut === "demandee");
  return (
    <div>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      {(moi.agent || moi.direction) && (
        <Carte titre="Demander une absence" style={{ marginBottom: "1rem" }}>
          <form onSubmit={demander} style={formLigne}>
            {moi.direction && (
              <label>Agent<br /><Choix valeur={form.agent} vide="Choisir…" libelle="Agent" options={(agents.data || []).filter((a) => !a.date_sortie).map((a) => [a.id, nomComplet(a)])}
                onChange={(agent) => setForm({ ...form, agent })} /></label>
            )}
            <label>Type<br /><Choix valeur={form.type} libelle="Type" options={Object.entries(ABSENCES)} onChange={(type) => setForm({ ...form, type })} /></label>
            <label>Du<br /><input type="date" required value={form.debut} onChange={(e) => setForm({ ...form, debut: e.target.value })} style={s.champ} /></label>
            <label>Au<br /><input type="date" required value={form.fin} onChange={(e) => setForm({ ...form, fin: e.target.value })} style={s.champ} /></label>
            <label>Motif<br /><input value={form.motif} onChange={(e) => setForm({ ...form, motif: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
            <label>Justificatif<br /><input type="file" aria-label="Justificatif" onChange={(e) => setFichier(e.target.files[0] || null)} style={{ fontSize: "12px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Demander</button>
          </form>
          <div style={{ ...s.note, marginTop: "8px" }}>Les jours se comptent du lundi au samedi ; les jours fériés ne sont pas déduits.</div>
        </Carte>
      )}
      <Carte titre="Demandes en attente" style={{ marginBottom: "1rem" }}>
        <Etat ressource={absences}>
          {() => (
            <Tableau vide="Aucune demande en attente." colonnes={["Agent", "Absence", "Du", "Au", "Jours", "Solde de congés", "Motif", ""]}
              lignes={enAttente.map((a) => [a.agent_nom, a.type_libelle, dateFr(a.debut), dateFr(a.fin), a.jours,
                a.type === "conge" ? <span key="s"><Solde valeur={a.solde} /> → <Solde valeur={a.solde - a.jours} /></span> : "—", texte(a.motif),
                <span key="d" style={{ display: "flex", gap: "4px", flexWrap: "wrap", alignItems: "center" }}>
                  {a.peut_decider && (
                    <>
                      <input value={notes[a.id] || ""} onChange={(e) => setNotes({ ...notes, [a.id]: e.target.value })} placeholder="Motif du refus"
                        aria-label="Motif du refus" style={{ ...s.champ, padding: "3px 6px", width: "130px" }} />
                      <button style={btnLigne} onClick={() => decider(a, "valider", "Absence validée.")}>Valider</button>
                      <button style={btnLigne} onClick={() => decider(a, "refuser", "Absence refusée.")}>Refuser</button>
                    </>
                  )}
                  {(moi.direction || a.agent === moi.agent) && <button style={btnLigne} onClick={() => decider(a, "annuler", "Demande annulée.")}>Annuler</button>}
                </span>])} />
          )}
        </Etat>
      </Carte>
      <Carte titre="Calendrier de l'équipe">
        <label style={{ fontSize: "13px", color: "#71717A" }}>Mois<br />
          <input type="month" value={mois} onChange={(e) => e.target.value && setMois(e.target.value)} style={s.champ} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={calendrier}>
            {(lignes) => (
              <Tableau vide={`Personne n'est absent en ${moisFr(mois)}.`} colonnes={["Agent", "Absence", "Du", "Au", "Jours"]}
                lignes={lignes.map((a) => [a.agent_nom, a.type_libelle, dateFr(a.debut), dateFr(a.fin), a.jours])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

function Imputation({ moi }) {
  const [periode, setPeriode] = useState({ du: `${new Date().getFullYear()}-01`, au: moisCourant() });
  const ressource = useDonnees("personnel/imputation/", periode);
  const reglage = useDonnees("personnel/reglage/");
  const [erreur, setErreur] = useState("");
  const maj = (champ) => (valeur) => api.put("personnel/reglage/", { [champ]: valeur })
    .then(() => { reglage.recharger(); ressource.recharger(); }).catch((err) => setErreur(messageErreur(err)));
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte style={{ marginBottom: "1rem" }}>
        <div style={formLigne}>
          <label>Du<br /><input type="month" value={periode.du} onChange={(e) => e.target.value && setPeriode({ ...periode, du: e.target.value })} style={s.champ} /></label>
          <label>Au<br /><input type="month" value={periode.au} onChange={(e) => e.target.value && setPeriode({ ...periode, au: e.target.value })} style={s.champ} /></label>
          <Etat ressource={reglage}>
            {(r) => (
              <div style={formLigne}>
                <label>Charges patronales (% du brut)<br />
                  <Saisie key={`c${r.taux_charges}`} valeur={r.taux_charges} largeur={80} peutEcrire={moi.direction} libelle="Charges patronales" onSauve={maj("taux_charges")} /></label>
                <label>Congés acquis par mois (jours)<br />
                  <Saisie key={`j${r.jours_par_mois}`} valeur={r.jours_par_mois} largeur={80} peutEcrire={moi.direction} libelle="Jours de congé par mois" onSauve={maj("jours_par_mois")} /></label>
              </div>
            )}
          </Etat>
        </div>
        <div style={{ ...s.note, marginTop: "8px" }}>Coût d'un mois : salaire brut du contrat × (1 + charges patronales), réparti selon les heures de la feuille validée ; pas de prorata pour un mois incomplet.</div>
      </Carte>
      <Etat ressource={ressource}>
        {(v) => (
          <div>
            {v.taux_charges === 0 && <div style={s.avertissement}>Charges patronales à 0 % : le coût imputé ne comprend que les salaires bruts.</div>}
            {v.sans_contrat.length > 0 && <div style={s.avertissement}>Sans contrat sur un mois imputé, coût compté à zéro : {v.sans_contrat.join(", ")}.</div>}
            <div style={grilleChiffres}>
              <Chiffre libelle="Heures validées">{heures(v.heures)}</Chiffre>
              <Chiffre libelle="Coût salarial imputé">{fcfa(v.cout)} FCFA</Chiffre>
            </div>
            <Carte titre="Par projet">
              <Tableau vide="Aucune feuille validée sur la période." colonnes={["Projet", "Agents", "Heures", "Coût imputé (FCFA)"]}
                lignes={v.lignes.map((l) => [l.projet ? <Link key="p" to={`/projets/${l.projet}`} style={s.lien}>{l.code}</Link> : "Hors projet",
                  l.agents, heures(l.heures), fcfa(l.cout)])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}
