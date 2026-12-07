import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { BASES, NATURES, ROLES_INDEMNITES, ROLES_SUIVI, STATUTS, debutAnnee, heures, nomComplet } from "./outils";

const ROUGE = { color: "#A3261B", fontWeight: 600 };
const ONGLETS = [
  { id: "benevoles", libelle: "Bénévoles", Contenu: Registre },
  { id: "heures", libelle: "Heures", Contenu: Heures },
  { id: "indemnites", libelle: "Indemnités et alertes", Contenu: Indemnites },
  { id: "valorisation", libelle: "Valorisation", Contenu: Valorisation },
];
const lien = (id, nom) => <Link key="b" to={`/benevoles/${id}`} style={s.lien}>{nom}</Link>;
export const Alertes = ({ alertes }) => (alertes.length ? <span style={ROUGE}>{alertes.map((a) => a.libelle).join(" · ")}</span> : "—");

// Bénévoles (IMPACT'LAB 360, module M14). L'onglet vit dans l'adresse.
export default function Benevoles() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Bénévoles</h1>
          <p style={s.sousTitre}>Engagement, affectations, heures valorisées, indemnités et risque de requalification</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des bénévoles" />
      </div>
      <Contenu peutSuivre={ROLES_SUIVI.includes(role)} peutIndemniser={ROLES_INDEMNITES.includes(role)} estDirection={role === "direction"} />
    </div>
  );
}

const VIDE = { nom: "", prenom: "", email: "", telephone: "", competences: "", date_engagement: "", date_charte: "" };

function Registre({ peutSuivre }) {
  const navigate = useNavigate();
  const ressource = useDonnees("benevoles/benevoles/");
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  const creer = (e) => {
    e.preventDefault();
    api.post("benevoles/benevoles/", { ...form, date_engagement: form.date_engagement || null, date_charte: form.date_charte || null })
      .then((res) => navigate(`/benevoles/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      {peutSuivre && (
        <Carte titre="Nouveau bénévole" style={{ marginBottom: "1rem" }}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <form onSubmit={creer} style={formLigne}>
            <label>Nom<br /><input required value={form.nom} onChange={champ("nom")} style={s.champ} /></label>
            <label>Prénom<br /><input value={form.prenom} onChange={champ("prenom")} style={s.champ} /></label>
            <label>Courriel<br /><input type="email" value={form.email} onChange={champ("email")} style={s.champ} /></label>
            <label>Téléphone<br /><input value={form.telephone} onChange={champ("telephone")} style={s.champ} /></label>
            <label>Compétences<br /><input value={form.competences} onChange={champ("competences")} style={s.champ} /></label>
            <label>Engagement signé le<br /><input type="date" value={form.date_engagement} onChange={champ("date_engagement")} style={s.champ} /></label>
            <label>Charte éthique signée le<br /><input type="date" value={form.date_charte} onChange={champ("date_charte")} style={s.champ} /></label>
            <button type="submit" style={s.btnPrimaire}>Créer</button>
          </form>
        </Carte>
      )}
      <Carte>
        <Etat ressource={ressource}>
          {(benevoles) => (
            <Tableau vide="Aucun bénévole." colonnes={["Bénévole", "Statut", "Engagement", "Charte", "Compétences", "Alerte de requalification"]}
              lignes={benevoles.map((b) => [lien(b.id, nomComplet(b)), <Pastille key="s" niveau={b.statut === "actif" ? "vert" : ""}>{STATUTS[b.statut]}</Pastille>,
                dateFr(b.date_engagement), dateFr(b.date_charte), texte(b.competences), <Alertes key="a" alertes={b.alertes} />])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function Heures({ peutSuivre }) {
  const [mois, setMois] = useState(aujourdHui().slice(0, 7));
  const ressource = useDonnees("benevoles/pointages/", { mois });
  const benevoles = useDonnees("benevoles/benevoles/");
  const affectations = useDonnees("benevoles/affectations/");
  const vide = { benevole: "", affectation: "", date: aujourdHui(), heures: "", description: "" };
  const [form, setForm] = useState(vide);
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const enregistrer = (e) => {
    e.preventDefault();
    api.post("benevoles/pointages/", { ...form, affectation: form.affectation || null })
      .then(() => { setMessage({ erreur: "", succes: "Heures enregistrées." }); setForm({ ...vide, benevole: form.benevole }); ressource.recharger(); })
      .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  const siennes = (affectations.data || []).filter((a) => String(a.benevole) === String(form.benevole));
  return (
    <div>
      {peutSuivre && (
        <Carte titre="Pointer des heures" style={{ marginBottom: "1rem" }}>
          {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
          {message.succes && <div style={s.succes}>{message.succes}</div>}
          <form onSubmit={enregistrer} style={formLigne}>
            <label>Bénévole<br /><Choix valeur={form.benevole} vide="Choisir…" libelle="Bénévole" options={(benevoles.data || []).filter((b) => b.statut === "actif").map((b) => [b.id, nomComplet(b)])}
              onChange={(benevole) => setForm({ ...form, benevole, affectation: "" })} /></label>
            <label>Affectation<br /><Choix valeur={form.affectation} vide="Sans affectation" libelle="Affectation"
              options={siennes.map((a) => [a.id, [a.projet_code, a.activite_libelle, a.role].filter(Boolean).join(" · ")])} onChange={(affectation) => setForm({ ...form, affectation })} /></label>
            <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
            <label>Heures<br /><input type="number" required min="0.25" max="24" step="0.25" value={form.heures} onChange={(e) => setForm({ ...form, heures: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
            <label>Description<br /><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
          </form>
        </Carte>
      )}
      <Carte>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Mois<br />
          <input type="month" value={mois} onChange={(e) => e.target.value && setMois(e.target.value)} style={s.champ} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(pointages) => (
              <div>
                <p style={{ fontSize: "14px" }}><strong>{heures(pointages.reduce((t, p) => t + Number(p.heures), 0))}</strong> pointées ce mois-ci.</p>
                <Tableau vide="Aucune heure pointée ce mois-ci." colonnes={["Date", "Bénévole", "Projet", "Heures", "Valorisation (FCFA)", "Description"]}
                  lignes={pointages.map((p) => [dateFr(p.date), lien(p.benevole, p.benevole_nom), texte(p.projet_code), heures(p.heures),
                    fcfa(Math.round(p.heures * p.taux)), texte(p.description)])} />
              </div>
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

function Indemnites({ peutIndemniser, estDirection }) {
  const annee = new Date().getFullYear();
  const ressource = useDonnees("benevoles/indemnites/", { annee });
  const alertes = useDonnees("benevoles/alertes/");
  const reglage = useDonnees("benevoles/reglage/");
  const benevoles = useDonnees("benevoles/benevoles/");
  const vide = { benevole: "", date: aujourdHui(), nature: "transport", montant: "", base: "justificatif", reference: "" };
  const [form, setForm] = useState(vide);
  const [fichier, setFichier] = useState(null);
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const majReglage = (champ) => (valeur) => api.put("benevoles/reglage/", { [champ]: valeur }).then(() => { reglage.recharger(); alertes.recharger(); })
    .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  const enregistrer = (e) => {
    e.preventDefault();
    const corps = new FormData();
    Object.entries(form).forEach(([cle, valeur]) => corps.append(cle, valeur));
    if (fichier) corps.append("justificatif", fichier);
    api.post("benevoles/indemnites/", corps)
      .then(() => { setMessage({ erreur: "", succes: "Indemnité enregistrée." }); setForm(vide); setFichier(null); e.target.reset(); ressource.recharger(); alertes.recharger(); })
      .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  return (
    <div>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      <Carte titre="Risque de requalification en contrat de travail" style={{ marginBottom: "1rem" }}>
        <Etat ressource={reglage}>
          {(r) => (
            <div style={formLigne}>
              <label>Seuil mensuel (FCFA)<br /><Saisie key={`m${r.seuil_mensuel}`} valeur={r.seuil_mensuel} largeur={120} afficher={fcfa} peutEcrire={estDirection} libelle="Seuil mensuel" onSauve={majReglage("seuil_mensuel")} /></label>
              <label>Mois consécutifs<br /><Saisie key={`n${r.seuil_mois}`} valeur={r.seuil_mois} largeur={80} peutEcrire={estDirection} libelle="Mois consécutifs" onSauve={majReglage("seuil_mois")} /></label>
            </div>
          )}
        </Etat>
        <div style={{ ...s.note, margin: "8px 0 12px" }}>Sur les douze derniers mois : un mois dont les indemnités atteignent le seuil, ou des indemnités versées autant de mois de suite.</div>
        <Etat ressource={alertes}>
          {(lignes) => (
            <Tableau vide="Aucun bénévole en alerte." colonnes={["Bénévole", "Alerte"]}
              lignes={lignes.map((b) => [lien(b.id, nomComplet(b)), <Alertes key="a" alertes={b.alertes} />])} />
          )}
        </Etat>
      </Carte>
      {peutIndemniser && (
        <Carte titre="Enregistrer une indemnité" style={{ marginBottom: "1rem" }}>
          <form onSubmit={enregistrer} style={formLigne}>
            <label>Bénévole<br /><Choix valeur={form.benevole} vide="Choisir…" libelle="Bénévole" options={(benevoles.data || []).map((b) => [b.id, nomComplet(b)])}
              onChange={(benevole) => setForm({ ...form, benevole })} /></label>
            <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
            <label>Nature<br /><Choix valeur={form.nature} libelle="Nature" options={Object.entries(NATURES)} onChange={(nature) => setForm({ ...form, nature })} /></label>
            <label>Montant (FCFA)<br /><input type="number" min="1" required value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "110px" }} /></label>
            <label>Base<br /><Choix valeur={form.base} libelle="Base" options={Object.entries(BASES)} onChange={(base) => setForm({ ...form, base })} /></label>
            <label>Référence<br /><input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} style={s.champ} /></label>
            <label>Justificatif<br /><input type="file" aria-label="Justificatif" onChange={(e) => setFichier(e.target.files[0] || null)} style={{ fontSize: "12px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
          </form>
          <div style={{ ...s.note, marginTop: "8px" }}>Indemnités non salariales (transport, restauration, logement), distinctes de la paie.</div>
        </Carte>
      )}
      <Carte titre={`Registre des indemnités ${annee}`}>
        <Etat ressource={ressource}>
          {(indemnites) => (
            <Tableau vide="Aucune indemnité cette année." colonnes={["Date", "Bénévole", "Nature", "Montant (FCFA)", "Base", "Référence", "Justificatif"]}
              lignes={indemnites.map((i) => [dateFr(i.date), lien(i.benevole, i.benevole_nom), NATURES[i.nature], fcfa(i.montant), BASES[i.base], texte(i.reference),
                i.justificatif ? <a key="j" href={i.justificatif} target="_blank" rel="noreferrer" style={s.lien}>Ouvrir</a> : "—"])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function Valorisation({ estDirection }) {
  const [periode, setPeriode] = useState({ du: debutAnnee(), au: aujourdHui() });
  const ressource = useDonnees("benevoles/valorisation/", periode);
  const reglage = useDonnees("benevoles/reglage/");
  const [erreur, setErreur] = useState("");
  const majTaux = (valeur) => api.put("benevoles/reglage/", { taux_horaire: valeur }).then(reglage.recharger).catch((err) => setErreur(messageErreur(err)));
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte style={{ marginBottom: "1rem" }}>
        <div style={formLigne}>
          <label>Du<br /><input type="date" value={periode.du} onChange={(e) => e.target.value && setPeriode({ ...periode, du: e.target.value })} style={s.champ} /></label>
          <label>Au<br /><input type="date" value={periode.au} onChange={(e) => e.target.value && setPeriode({ ...periode, au: e.target.value })} style={s.champ} /></label>
          <Etat ressource={reglage}>
            {(r) => (
              <label>Taux des prochains pointages (FCFA/h)<br />
                <Saisie key={r.taux_horaire} valeur={r.taux_horaire} largeur={100} afficher={fcfa} peutEcrire={estDirection} libelle="Taux horaire" onSauve={majTaux} />
              </label>
            )}
          </Etat>
        </div>
        <div style={{ ...s.note, marginTop: "8px" }}>Chaque heure garde le taux en vigueur le jour où elle a été pointée.</div>
      </Carte>
      <Etat ressource={ressource}>
        {(v) => (
          <div>
            <div style={grilleChiffres}>
              <Chiffre libelle="Heures de bénévolat">{heures(v.heures)}</Chiffre>
              <Chiffre libelle="Contribution en nature valorisée">{fcfa(v.valeur)} FCFA</Chiffre>
            </div>
            <Carte titre="Par projet">
              <Tableau vide="Aucune heure sur la période." colonnes={["Projet", "Bénévoles", "Heures", "Valorisation (FCFA)"]}
                lignes={v.lignes.map((l) => [l.projet ? <Link key="p" to={`/projets/${l.projet}`} style={s.lien}>{l.code}</Link> : "Sans affectation",
                  l.benevoles, heures(l.heures), fcfa(l.valeur)])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}
