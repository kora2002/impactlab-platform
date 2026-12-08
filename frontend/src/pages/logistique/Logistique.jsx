import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, exporterCsv, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { corpsMultipart, MULTIPART } from "../ethique/outils";
import { Archives } from "./Archives";
import { Immobilisations, Reservations, Stocks } from "./Biens";
import { Missions } from "./Missions";
import { CANAUX, ENCADREMENT, FORMATS, SECRETARIAT, SENS, STATUTS_COURRIER, TYPES_VISITE, annees, dateHeure, useEnvoi } from "./outils";

// Logistique, missions, courrier et archives (IMPACT'LAB 360, module M19). Les onglets dépendent du rôle ; l'onglet vit dans l'adresse.
export default function Logistique() {
  const [params, setParams] = useSearchParams();
  const role = useAuth().utilisateur?.role;
  const onglets = [
    { id: "courrier", libelle: "Courrier", Contenu: Courrier, visible: true },
    { id: "archives", libelle: "Archives", Contenu: Archives, visible: true },
    { id: "missions", libelle: "Missions", Contenu: Missions, visible: true },
    { id: "reservations", libelle: "Véhicules et salles", Contenu: Reservations, visible: true },
    { id: "stocks", libelle: "Stocks", Contenu: Stocks, visible: ENCADREMENT.includes(role) },
    { id: "immobilisations", libelle: "Immobilisations", Contenu: Immobilisations, visible: ENCADREMENT.includes(role) },
    { id: "visites", libelle: "Visites et appels", Contenu: Visites, visible: SECRETARIAT.includes(role) },
  ].filter((o) => o.visible);
  const actif = onglets.find((o) => o.id === params.get("onglet")) || onglets[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Logistique</h1>
          <p style={s.sousTitre}>Courrier, archives, missions, réservations, stocks et immobilisations (manuel de procédures, chapitres III et IV)</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={onglets} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques de la logistique" />
      </div>
      <Contenu role={role} secretariat={SECRETARIAT.includes(role)} />
    </div>
  );
}

// ─── Courrier (M19-01) ────────────────────────────────────────────────────────

export function StatutCourrier({ c }) {
  const [libelle, niveau] = c.sens === "depart" ? ["Expédié", "vert"] : STATUTS_COURRIER[c.statut];
  return <>
    <Pastille niveau={niveau}>{libelle}</Pastille>
    {c.en_retard && <> <Pastille niveau="rouge">En retard</Pastille></>}
  </>;
}

function Courrier({ secretariat }) {
  // Le registre s'ouvre sur l'année en cours ; un courrier imputé de l'an passé reste visible pour la personne chargée
  const [filtres, setFiltres] = useState({ annee: secretariat ? String(new Date().getFullYear()) : "", sens: "", statut: "", q: "" });
  const params = Object.fromEntries(Object.entries(filtres).filter(([, v]) => v));
  const registre = useDonnees("logistique/courriers/", params);
  const changer = (cle) => (valeur) => setFiltres({ ...filtres, [cle]: valeur });
  const exporter = (liste) => exporterCsv(`registre-courrier-${filtres.annee || "tout"}.csv`, [
    ["Numéro", "Sens", "Date", "Canal", "Correspondant", "Objet", "Référence", "Imputé à", "Échéance", "Statut", "Suite donnée"],
    ...liste.map((c) => [c.numero, c.sens_libelle, dateFr(c.date), c.canal_libelle, c.correspondant, c.objet, c.reference,
      c.impute_a_nom, dateFr(c.echeance), c.sens === "depart" ? "Expédié" : c.statut_libelle, c.suite])]);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {secretariat && <NouveauCourrier onCree={registre.recharger} />}
      <Carte titre={secretariat ? "Registre du courrier" : "Courriers qui vous sont imputés"}>
        <div style={formLigne}>
          <label>Année<br /><Choix valeur={filtres.annee} vide="Toutes" libelle="Année du registre" options={annees()} onChange={changer("annee")} /></label>
          <label>Sens<br /><Choix valeur={filtres.sens} vide="Tous" libelle="Sens" options={Object.entries(SENS)} onChange={changer("sens")} /></label>
          <label>Statut<br /><Choix valeur={filtres.statut} vide="Tous" libelle="Statut" options={Object.entries(STATUTS_COURRIER).map(([k, [l]]) => [k, l])} onChange={changer("statut")} /></label>
          <label>Recherche<br /><input type="search" defaultValue={filtres.q} placeholder="Numéro, objet, correspondant" style={{ ...s.champ, minWidth: "240px" }}
            onKeyDown={(e) => e.key === "Enter" && changer("q")(e.target.value)} onBlur={(e) => changer("q")(e.target.value)} /></label>
        </div>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={registre}>
            {(liste) => (
              <>
                <Tableau vide="Aucun courrier." colonnes={["Numéro", "Date", "Sens", "Correspondant", "Objet", "Imputé à", "Échéance", "Statut"]}
                  lignes={liste.map((c) => [<Link key="n" to={`/logistique/courriers/${c.id}`} style={s.lien}>{c.numero}</Link>, dateFr(c.date),
                    c.sens_libelle, c.correspondant, c.objet, texte(c.impute_a_nom), dateFr(c.echeance), <StatutCourrier key="s" c={c} />])} />
                {liste.length > 0 && <button type="button" style={{ ...s.btnSecondaire, marginTop: "10px" }} onClick={() => exporter(liste)}>Exporter le registre (CSV)</button>}
              </>
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

const COURRIER = { sens: "arrivee", canal: "courrier", date: aujourdHui(), correspondant: "", objet: "", reference: "", en_reponse_a: "" };

function NouveauCourrier({ onCree }) {
  const [form, setForm] = useState(COURRIER);
  const [fichier, setFichier] = useState(null);
  const [succes, setSucces] = useState("");
  const ouvertes = useDonnees("logistique/courriers/", { sens: "arrivee" });
  // une arrivée enregistrée rejoint le menu « En réponse à » ; une arrivée à laquelle on répond en sort
  const [erreur, envoyer] = useEnvoi(() => { onCree(); ouvertes.recharger(); });
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  const enregistrer = (e) => {
    e.preventDefault();
    const champs = { ...form, en_reponse_a: form.sens === "depart" ? form.en_reponse_a : "" };
    envoyer(api.post("logistique/courriers/", corpsMultipart(champs, fichier ? [fichier] : [], "fichier"), MULTIPART)).then((r) => {
      if (!r) return;
      setSucces(`Courrier enregistré sous le numéro ${r.data.numero}.`);
      setForm({ ...COURRIER, sens: form.sens });
      setFichier(null);
      e.target.reset();
    });
  };
  const arrivees = (ouvertes.data || []).filter((c) => c.statut !== "traite").map((c) => [c.id, `${c.numero} — ${c.objet}`]);
  return (
    <Carte titre="Enregistrer un courrier ou un courriel">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {succes && <div style={s.succes} role="status">{succes}</div>}
      <form onSubmit={enregistrer} style={{ display: "grid", gap: "10px" }}>
        <div style={formLigne}>
          <label>Sens<br /><Choix valeur={form.sens} libelle="Sens" options={Object.entries(SENS)} onChange={changer("sens")} /></label>
          <label>Canal<br /><Choix valeur={form.canal} libelle="Canal" options={Object.entries(CANAUX)} onChange={changer("canal")} /></label>
          <label>{form.sens === "arrivee" ? "Reçu le" : "Envoyé le"}<br /><input type="date" required max={aujourdHui()} value={form.date} onChange={changer("date")} style={s.champ} /></label>
          <label>{form.sens === "arrivee" ? "Expéditeur" : "Destinataire"}<br /><input required maxLength={200} value={form.correspondant} onChange={changer("correspondant")} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Référence de la lettre<br /><input maxLength={100} value={form.reference} onChange={changer("reference")} style={s.champ} /></label>
        </div>
        <div style={formLigne}>
          <label>Objet<br /><input required maxLength={300} value={form.objet} onChange={changer("objet")} style={{ ...s.champ, minWidth: "320px" }} /></label>
          {form.sens === "depart" && <label>En réponse à<br /><Choix valeur={form.en_reponse_a} vide="Aucun courrier" libelle="Courrier arrivé auquel il répond" options={arrivees} onChange={changer("en_reponse_a")} /></label>}
          <label>Numérisation<br /><input type="file" accept={FORMATS} onChange={(e) => setFichier(e.target.files[0] || null)} /></label>
          <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
        </div>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>Le numéro (CA pour l'arrivée, CD pour le départ, puis l'année et le rang) est attribué à l'enregistrement et ne change plus. Un départ qui répond à un courrier arrivé le marque traité.</div>
    </Carte>
  );
}

// ─── Visites et appels (M19-02) ───────────────────────────────────────────────

const VISITE = { type: "visite", date: "", personne: "", organisme: "", contact: "", objet: "", personne_vue: "", suite: "" };

function Visites() {
  const visites = useDonnees("logistique/visites/");
  const [form, setForm] = useState(VISITE);
  const [erreur, envoyer] = useEnvoi(visites.recharger);
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  const noter = (e) => {
    e.preventDefault();
    envoyer(api.post("logistique/visites/", { ...form, date: new Date(form.date).toISOString() })).then((r) => r && setForm(VISITE));
  };
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Noter une visite ou un appel important">
        {erreur && <div style={s.erreur}>{erreur}</div>}
        <form onSubmit={noter} style={{ display: "grid", gap: "10px" }}>
          <div style={formLigne}>
            <label>Type<br /><Choix valeur={form.type} libelle="Type" options={Object.entries(TYPES_VISITE)} onChange={changer("type")} /></label>
            <label>Date et heure<br /><input type="datetime-local" required value={form.date} onChange={changer("date")} style={s.champ} /></label>
            <label>Personne<br /><input required maxLength={200} value={form.personne} onChange={changer("personne")} style={s.champ} /></label>
            <label>Organisme<br /><input maxLength={200} value={form.organisme} onChange={changer("organisme")} style={s.champ} /></label>
            <label>Téléphone ou courriel<br /><input maxLength={200} value={form.contact} onChange={changer("contact")} style={s.champ} /></label>
          </div>
          <div style={formLigne}>
            <label>Objet<br /><input required maxLength={300} value={form.objet} onChange={changer("objet")} style={{ ...s.champ, minWidth: "280px" }} /></label>
            <label>Personne rencontrée ou demandée<br /><input maxLength={200} value={form.personne_vue} onChange={changer("personne_vue")} style={s.champ} /></label>
            <label>Suite<br /><input value={form.suite} onChange={changer("suite")} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Noter</button>
          </div>
        </form>
      </Carte>
      <Carte titre="Registre des visites et appels">
        <Etat ressource={visites}>
          {(liste) => (
            <Tableau vide="Aucune visite notée." colonnes={["Date", "Type", "Personne", "Objet", "Rencontré(e)", "Suite", "Noté par", ""]}
              lignes={liste.map((v) => [dateHeure(v.date), v.type_libelle, [v.personne, v.organisme, v.contact].filter(Boolean).join(" · "), v.objet,
                texte(v.personne_vue), texte(v.suite), v.saisi_par_nom,
                <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`logistique/visites/${v.id}/`))}>Supprimer</button>])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}
