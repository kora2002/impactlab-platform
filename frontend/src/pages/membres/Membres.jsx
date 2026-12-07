import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, pct, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { CATEGORIES, MODES, NATURES, ROLES_PAIEMENT, STATUTS, STATUTS_SANCTION, TEINTE_STATUT, TYPES, TYPES_SANCTION, nomComplet } from "./outils";

const ROUGE = { color: "#A3261B", fontWeight: 600 };
const ONGLETS = [
  { id: "membres", libelle: "Membres", Contenu: Registre },
  { id: "cotisations", libelle: "Cotisations", Contenu: Cotisations },
  { id: "votants", libelle: "Votants de l'AG", Contenu: Votants },
  { id: "sanctions", libelle: "Sanctions", Contenu: Sanctions },
];
const lien = (m) => <Link to={`/membres/${m.id}`} style={s.lien}>{nomComplet(m)}</Link>;

// Membres et cotisations (IMPACT'LAB 360, module M12). L'onglet vit dans l'adresse.
export default function Membres() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Membres et cotisations</h1>
          <p style={s.sousTitre}>Registre des membres, admission, cotisations, droit de vote à l'AG et sanctions</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des membres" />
      </div>
      <Contenu estDirection={role === "direction"} peutPayer={ROLES_PAIEMENT.includes(role)} />
    </div>
  );
}

const VIDE = { type: "physique", nom: "", prenom: "", representant: "", categorie: "adherent", email: "", telephone: "" };

function Registre({ estDirection }) {
  const navigate = useNavigate();
  const [filtres, setFiltres] = useState({ statut: "", categorie: "" });
  const ressource = useDonnees("membres/membres/", Object.fromEntries(Object.entries(filtres).filter(([, v]) => v)));
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const creer = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("membres/membres/", form).then((res) => navigate(`/membres/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const saisir = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  return (
    <div>
      {estDirection && (
        <Carte titre="Nouvelle demande d'adhésion" style={{ marginBottom: "1rem" }}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <form onSubmit={creer} style={formLigne}>
            <label>Type<br /><Choix valeur={form.type} libelle="Type de personne" options={Object.entries(TYPES)} onChange={(type) => setForm({ ...form, type })} /></label>
            <label>{form.type === "morale" ? "Organisation" : "Nom"}<br /><input required value={form.nom} onChange={saisir("nom")} style={s.champ} /></label>
            {form.type === "morale"
              ? <label>Représentant<br /><input value={form.representant} onChange={saisir("representant")} style={s.champ} /></label>
              : <label>Prénom<br /><input value={form.prenom} onChange={saisir("prenom")} style={s.champ} /></label>}
            <label>Catégorie<br /><Choix valeur={form.categorie} libelle="Catégorie" options={Object.entries(CATEGORIES)} onChange={(categorie) => setForm({ ...form, categorie })} /></label>
            <label>Courriel<br /><input type="email" value={form.email} onChange={saisir("email")} style={s.champ} /></label>
            <label>Téléphone<br /><input value={form.telephone} onChange={saisir("telephone")} style={s.champ} /></label>
            <button type="submit" style={s.btnPrimaire}>Enregistrer la demande</button>
          </form>
        </Carte>
      )}
      <Carte>
        <div style={{ ...formLigne, marginBottom: "12px" }}>
          <label>Statut<br /><Choix valeur={filtres.statut} vide="Tous" libelle="Filtrer par statut" options={Object.entries(STATUTS)} onChange={(statut) => setFiltres({ ...filtres, statut })} /></label>
          <label>Catégorie<br /><Choix valeur={filtres.categorie} vide="Toutes" libelle="Filtrer par catégorie" options={Object.entries(CATEGORIES)} onChange={(categorie) => setFiltres({ ...filtres, categorie })} /></label>
        </div>
        <Etat ressource={ressource}>
          {(membres) => (
            <Tableau vide="Aucun membre." colonnes={["N°", "Membre", "Type", "Catégorie", "Statut", "Adhésion", "À jour aujourd'hui"]}
              lignes={membres.map((m) => [
                texte(m.numero), lien(m), TYPES[m.type], CATEGORIES[m.categorie],
                <Pastille key="s" niveau={TEINTE_STATUT[m.statut]}>{STATUTS[m.statut]}</Pastille>,
                dateFr(m.date_adhesion),
                m.a_jour === null ? "—" : m.a_jour ? (m.suspendu ? <span key="a" style={ROUGE}>Suspendu</span> : "Oui") : <span key="a" style={ROUGE}>Non</span>,
              ])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function Cotisations({ estDirection, peutPayer }) {
  const [annee, setAnnee] = useState(new Date().getFullYear());
  const ressource = useDonnees("membres/cotisations/", { annee });
  const [erreur, setErreur] = useState("");
  const majBareme = (champ) => (valeur) => {
    setErreur("");
    api.put(`membres/baremes/${annee}/`, { [champ]: valeur || null }).then(ressource.recharger).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte style={{ marginBottom: "1rem" }}>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Année<br />
          <Choix valeur={annee} libelle="Année" options={[0, 1, 2, 3].map((e) => { const a = new Date().getFullYear() + 1 - e; return [a, String(a)]; })}
            onChange={(a) => setAnnee(Number(a))} />
        </label>
      </Carte>
      <Etat ressource={ressource}>
        {(appel) => (
          <div>
            <div style={grilleChiffres}>
              <Chiffre libelle="Cotisations dues">{fcfa(appel.du)} FCFA</Chiffre>
              <Chiffre libelle="Cotisations payées">{fcfa(appel.paye)} FCFA</Chiffre>
              <Chiffre libelle="Taux de recouvrement">{pct(appel.taux, 0)}</Chiffre>
            </div>
            <Carte titre={`Barème ${annee}`} style={{ marginBottom: "1rem" }}>
              <div style={formLigne}>
                {[["droit_adhesion", "Droit d'adhésion"], ["cotisation_physique", "Cotisation, personne physique"], ["cotisation_morale", "Cotisation, personne morale"]].map(([champ, libelle]) => (
                  <label key={champ}>{libelle} (FCFA)<br />
                    <Saisie key={`${champ}${appel.bareme[champ]}`} valeur={appel.bareme[champ]} largeur={130} afficher={fcfa} peutEcrire={estDirection} libelle={libelle} onSauve={majBareme(champ)} />
                  </label>
                ))}
                <label>Date limite de paiement<br />
                  <Saisie key={`d${appel.bareme.date_limite}`} type="date" valeur={appel.bareme.date_limite} largeur={150} afficher={dateFr} peutEcrire={estDirection}
                    libelle="Date limite de paiement" onSauve={majBareme("date_limite")} />
                </label>
              </div>
              <div style={{ ...s.note, marginTop: "8px" }}>Jusqu'à la date limite, la cotisation de l'année précédente suffit pour être à jour.</div>
            </Carte>
            {peutPayer && <NouveauPaiement lignes={appel.lignes} annee={annee} bareme={appel.bareme} recharger={ressource.recharger} />}
            <Carte titre={`${appel.lignes.length} membre(s) redevable(s) en ${annee}`}>
              <Tableau vide="Aucun membre redevable cette année." colonnes={["N°", "Membre", "Dû", "Payé", "Reste", "À jour"]}
                lignes={appel.lignes.map((l) => [texte(l.numero), lien(l), fcfa(l.du), fcfa(l.paye),
                  l.reste ? <span key="r" style={ROUGE}>{fcfa(l.reste)}</span> : "0", l.a_jour ? "Oui" : <span key="a" style={ROUGE}>Non</span>])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}

function NouveauPaiement({ lignes, annee, bareme, recharger }) {
  const vide = { membre: "", nature: "cotisation", annee, montant: "", date: aujourdHui(), mode: "mobile_money", reference: "" };
  const [form, setForm] = useState(vide);
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const choisir = (membre) => {
    const ligne = lignes.find((l) => String(l.id) === membre);
    setForm({ ...form, membre, montant: ligne ? ligne.reste || ligne.du : form.montant });
  };
  const enregistrer = (e) => {
    e.preventDefault();
    api.post("membres/paiements/", form)
      .then((res) => { setMessage({ erreur: "", succes: `Paiement enregistré, reçu ${res.data.numero_recu}.` }); setForm(vide); recharger(); })
      .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  return (
    <Carte titre="Enregistrer un paiement" style={{ marginBottom: "1rem" }}>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      <form onSubmit={enregistrer} style={formLigne}>
        <label>Membre<br /><Choix valeur={form.membre} vide="Choisir…" libelle="Membre" options={lignes.map((l) => [l.id, nomComplet(l)])} onChange={choisir} /></label>
        <label>Nature<br /><Choix valeur={form.nature} libelle="Nature" options={Object.entries(NATURES)}
          onChange={(nature) => setForm({ ...form, nature, montant: nature === "adhesion" ? bareme.droit_adhesion : form.montant })} /></label>
        <label>Montant (FCFA)<br /><input type="number" min="1" required value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "120px" }} /></label>
        <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
        <label>Mode<br /><Choix valeur={form.mode} libelle="Mode de paiement" options={Object.entries(MODES)} onChange={(mode) => setForm({ ...form, mode })} /></label>
        <label>Référence<br /><input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} style={s.champ} /></label>
        <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>Les membres en demande se paient depuis leur fiche (droit d'adhésion).</div>
    </Carte>
  );
}

function Votants() {
  const [jour, setJour] = useState(aujourdHui());
  const ressource = useDonnees("membres/votants/", { date: jour });
  return (
    <Carte>
      <label style={{ fontSize: "13px", color: "#71717A" }}>Date de l'AG<br />
        <input type="date" value={jour} onChange={(e) => e.target.value && setJour(e.target.value)} style={s.champ} />
      </label>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(d) => (
            <div>
              <p style={{ fontSize: "14px" }}><strong>{d.votants.length}</strong> membre(s) peuvent voter le {dateFr(d.date)} : fondateurs et adhérents à jour de cotisation et non suspendus.</p>
              <Tableau vide="Aucun votant à cette date." colonnes={["N°", "Membre", "Catégorie", "Type"]}
                lignes={d.votants.map((m) => [texte(m.numero), lien(m), CATEGORIES[m.categorie], TYPES[m.type]])} />
            </div>
          )}
        </Etat>
      </div>
    </Carte>
  );
}

function Sanctions({ estDirection }) {
  const ressource = useDonnees("membres/sanctions/");
  const membres = useDonnees("membres/membres/", { statut: "actif" });
  const [form, setForm] = useState({ membre: "", type: "avertissement", date_saisine: aujourdHui(), motif: "" });
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); membres.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const prononcer = (sanction) => {
    // shortcut: dates saisies par les boîtes natives du navigateur ; un formulaire dédié si l'usage s'installe
    const date = window.prompt("Date de la décision (AAAA-MM-JJ)", aujourdHui());
    if (!date) return;
    const fin = sanction.type === "suspension" ? window.prompt("Fin de la suspension (AAAA-MM-JJ), vide si indéterminée", "") : "";
    envoyer(api.post(`membres/sanctions/${sanction.id}/prononcer/`, { date_decision: date, fin_suspension: fin || null }));
  };
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {estDirection && (
        <Carte titre="Saisir l'organe compétent" style={{ marginBottom: "1rem" }}>
          <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("membres/sanctions/", form)).then((ok) => { if (ok) setForm({ ...form, motif: "" }); }); }}>
            <label>Membre<br /><Choix valeur={form.membre} vide="Choisir…" libelle="Membre" options={(membres.data || []).map((m) => [m.id, nomComplet(m)])} onChange={(membre) => setForm({ ...form, membre })} /></label>
            <label>Sanction envisagée<br /><Choix valeur={form.type} libelle="Sanction" options={Object.entries(TYPES_SANCTION)} onChange={(type) => setForm({ ...form, type })} /></label>
            <label>Saisine le<br /><input type="date" required value={form.date_saisine} onChange={(e) => setForm({ ...form, date_saisine: e.target.value })} style={s.champ} /></label>
            <label>Motif<br /><input required value={form.motif} onChange={(e) => setForm({ ...form, motif: e.target.value })} style={{ ...s.champ, minWidth: "260px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Saisir</button>
          </form>
        </Carte>
      )}
      <Carte>
        <Etat ressource={ressource}>
          {(sanctions) => (
            <Tableau vide="Aucune sanction." colonnes={["Membre", "Sanction", "Saisine", "Motif", "Statut", "Décision", ""]}
              lignes={sanctions.map((x) => [
                <Link key="m" to={`/membres/${x.membre}`} style={s.lien}>{x.membre_nom}</Link>, TYPES_SANCTION[x.type], dateFr(x.date_saisine), x.motif,
                STATUTS_SANCTION[x.statut],
                x.date_decision ? `${dateFr(x.date_decision)}${x.fin_suspension ? ` → ${dateFr(x.fin_suspension)}` : ""}` : "—",
                estDirection && x.statut === "instruction" && (
                  <span key="a">
                    <button style={btnLigne} onClick={() => prononcer(x)}>Prononcer</button>
                    <button style={btnLigne} onClick={() => envoyer(api.post(`membres/sanctions/${x.id}/classer/`))}>Classer</button>
                  </span>
                ),
              ])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}
