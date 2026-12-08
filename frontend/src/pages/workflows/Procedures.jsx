import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { ROLES } from "../../components/layout/menu";
import { Onglets } from "../../components/ui/Onglets";
import Pagination from "../../components/ui/Pagination";
import useListePaginee, { TAILLE_PAGE } from "../../hooks/useListePaginee";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { dateHeure } from "../ethique/outils";
import { btnLigne, fcfa } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { FormVersion } from "./Procedure";
import { AUTEURS_NOTE, NATURES, ROLES_PARAMETRAGE, STATUTS_DEMANDE, STATUTS_VERSION, useEnvoi } from "./outils";

const OPTIONS_ROLES = Object.entries(ROLES);
const ONGLETS = [
  { id: "manuel", libelle: "Manuel", Contenu: Manuel, roles: null },
  { id: "circuits", libelle: "Circuits", Contenu: Circuits, roles: null },
  { id: "demandes", libelle: "Demandes", Contenu: Demandes, roles: null },
  { id: "delegations", libelle: "Délégations et intérims", Contenu: Delegations, roles: null },
  { id: "modeles", libelle: "Modèles de documents", Contenu: Modeles, roles: null },
  { id: "indicateurs", libelle: "Indicateurs", Contenu: Indicateurs, roles: ROLES_PARAMETRAGE },
  { id: "journal", libelle: "Journal d'audit", Contenu: JournalAudit, roles: ["direction"] },
];

// Référentiel des procédures et moteur de circuits (IMPACT'LAB 360, module M20). L'onglet vit dans l'adresse.
export default function Procedures() {
  const [params, setParams] = useSearchParams();
  const role = useAuth().utilisateur?.role;
  const onglets = ONGLETS.filter((o) => !o.roles || o.roles.includes(role));
  const actif = onglets.find((o) => o.id === params.get("onglet")) || onglets[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Procédures et circuits</h1>
          <p style={s.sousTitre}>Manuel de procédures versionné, circuits de validation, délégations, modèles et journal d'audit</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={onglets} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des procédures" />
      </div>
      <Contenu role={role} />
    </div>
  );
}

const champ = (largeur) => ({ ...s.champ, minWidth: largeur });

// ─── Manuel : procédures en vigueur et notes (M20-01, M20-06) ─────────────────

function Manuel({ role }) {
  const procedures = useDonnees("workflows/procedures/");
  const notes = useDonnees("workflows/notes/");
  const [nouvelle, setNouvelle] = useState(false);
  const direction = role === "direction";
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Procédures publiées">
        {direction && (
          <div style={{ marginBottom: "10px" }}>
            <button type="button" style={s.btnSecondaire} onClick={() => setNouvelle(!nouvelle)}>
              {nouvelle ? "Fermer" : "Publier une nouvelle procédure"}
            </button>
            {nouvelle && <FormVersion apres={() => { setNouvelle(false); procedures.recharger(); }} />}
          </div>
        )}
        <Etat ressource={procedures}>
          {(liste) => {
            // Une ligne par procédure : la version en vigueur, sinon la plus récente
            const parCode = {};
            liste.forEach((p) => { if (!parCode[p.code] || p.statut === "en_vigueur") parCode[p.code] = p; });
            return (
              <Tableau colonnes={["Procédure", "Rubrique", "Version", "Depuis le", "Note", "Statut"]} vide="Aucune procédure publiée."
                lignes={Object.values(parCode).map((p) => [
                  <Link key="t" to={`/procedures/manuel/${p.code}`} style={s.lien}>{p.titre}</Link>,
                  texte(p.rubrique), p.version, dateFr(p.date_effet), texte(p.note_numero),
                  <Pastille key="s" niveau={STATUTS_VERSION[p.statut][1]}>{STATUTS_VERSION[p.statut][0]}</Pastille>,
                ])} />
            );
          }}
        </Etat>
      </Carte>
      <Carte titre="Notes du PCA et de la DE (manuel I.2)">
        {direction && <FormNote apres={notes.recharger} />}
        <Etat ressource={notes}>
          {(liste) => (
            <Tableau colonnes={["Numéro", "Auteur", "Date", "Objet", "Note signée"]} vide="Aucune note enregistrée."
              lignes={liste.map((n) => [n.numero, AUTEURS_NOTE[n.auteur], dateFr(n.date), n.objet,
                n.fichier ? <a key="f" href={n.fichier} target="_blank" rel="noreferrer" style={s.lien}>Ouvrir</a> : "—"])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function FormNote({ apres }) {
  const vide = { numero: "", auteur: "de", objet: "", date: "" };
  const [note, setNote] = useState(vide);
  const [fichier, setFichier] = useState(null);
  const [erreur, envoyer] = useEnvoi(apres);
  const soumettre = (e) => {
    e.preventDefault();
    const corps = new FormData();
    Object.entries(note).forEach(([cle, valeur]) => corps.append(cle, valeur));
    if (fichier) corps.append("fichier", fichier);
    envoyer(api.post("workflows/notes/", corps, { headers: { "Content-Type": "multipart/form-data" } }))
      .then((ok) => ok && setNote(vide));
  };
  return (
    <form onSubmit={soumettre} style={{ ...formLigne, marginBottom: "12px" }}>
      {erreur && <div style={{ ...s.erreur, width: "100%" }}>{erreur}</div>}
      <label>Numéro<br /><input required value={note.numero} onChange={(e) => setNote({ ...note, numero: e.target.value })} placeholder="N°004/2026/PCA" style={champ("150px")} /></label>
      <label>Auteur<br /><Choix valeur={note.auteur} libelle="Auteur de la note" options={Object.entries(AUTEURS_NOTE)} onChange={(auteur) => setNote({ ...note, auteur })} /></label>
      <label>Date<br /><input type="date" required value={note.date} onChange={(e) => setNote({ ...note, date: e.target.value })} style={s.champ} /></label>
      <label>Objet<br /><input required value={note.objet} onChange={(e) => setNote({ ...note, objet: e.target.value })} style={champ("240px")} /></label>
      <label>Note signée<br /><input type="file" onChange={(e) => setFichier(e.target.files[0])} /></label>
      <button type="submit" style={s.btnPrimaire}>Enregistrer la note</button>
    </form>
  );
}

// ─── Circuits : bibliothèque et paramétrage sans code (M20-02, M20-03) ────────

function Circuits({ role }) {
  const circuits = useDonnees("workflows/circuits/");
  const peut = ROLES_PARAMETRAGE.includes(role);
  const [erreur, envoyer] = useEnvoi(circuits.recharger);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <p style={s.note}>
        Les circuits marqués d'un module sont exécutés par l'écran de ce module : ils sont décrits ici pour la bibliothèque.
        Les circuits « Moteur » suivent les demandes de l'onglet Demandes. Délais en jours ouvrés ; un seuil rend l'étape
        obligatoire seulement au-delà de ce montant ; après le délai, l'étape passe aussi au rôle d'escalade.
      </p>
      {peut && <FormCircuit envoyer={envoyer} />}
      <Etat ressource={circuits}>
        {(liste) => liste.map((c) => <CarteCircuit key={c.id} c={c} peut={peut} envoyer={envoyer} />)}
      </Etat>
    </div>
  );
}

function CarteCircuit({ c, peut, envoyer }) {
  const [etape, setEtape] = useState({ libelle: "", role: "direction", seuil: "", delai: 3 });
  const modifier = (e, champs) => envoyer(api.patch(`workflows/etapes/${e.id}/`, champs));
  const nombre = (e, cle) => (
    <input type="number" min="0" defaultValue={e[cle] ?? ""} aria-label={cle} style={{ ...s.champ, width: "110px", padding: "4px 6px" }}
      onBlur={(ev) => String(ev.target.value) !== String(e[cle] ?? "") && modifier(e, { [cle]: ev.target.value === "" ? null : ev.target.value })} />
  );
  return (
    <Carte>
      <div style={{ display: "flex", justifyContent: "space-between", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
        <div style={s.titreCarte}>{c.libelle} <span style={s.note}>· {texte(c.source)}</span></div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          {c.module ? <Link to={c.lien || "/"} style={s.lien}>Module : {c.module}</Link> : <Pastille niveau="vert">Moteur</Pastille>}
          {!c.actif && <Pastille niveau="orange">Désactivé</Pastille>}
          {peut && <button type="button" style={btnLigne} onClick={() => envoyer(api.patch(`workflows/circuits/${c.id}/`, { actif: !c.actif }))}>
            {c.actif ? "Désactiver" : "Activer"}</button>}
        </div>
      </div>
      {c.condition && <p style={{ ...s.note, margin: "0 0 8px" }}>{c.condition}</p>}
      <Tableau colonnes={["Ordre", "Étape", "Rôle", "Seuil (FCFA)", "Délai (jours)", "Escalade", ...(peut ? [""] : [])]} vide="Aucune étape."
        lignes={c.etapes.map((e) => [
          e.ordre, e.libelle,
          <Choix key="r" valeur={e.role} libelle="Rôle de l'étape" options={OPTIONS_ROLES} peutEcrire={peut} onChange={(r) => modifier(e, { role: r })} />,
          peut ? nombre(e, "seuil") : (e.seuil ? fcfa(e.seuil) : "—"),
          peut ? nombre(e, "delai") : e.delai,
          <Choix key="x" valeur={e.role_escalade} libelle="Rôle d'escalade" options={OPTIONS_ROLES} peutEcrire={peut} onChange={(r) => modifier(e, { role_escalade: r })} />,
          ...(peut ? [<button key="d" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`workflows/etapes/${e.id}/`))}>Retirer</button>] : []),
        ])} />
      {peut && (
        <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(ev) => {
          ev.preventDefault();
          envoyer(api.post("workflows/etapes/", { ...etape, circuit: c.id, ordre: c.etapes.length + 1, seuil: etape.seuil || null }))
            .then((ok) => ok && setEtape({ ...etape, libelle: "", seuil: "" }));
        }}>
          <label>Nouvelle étape<br /><input required value={etape.libelle} onChange={(ev) => setEtape({ ...etape, libelle: ev.target.value })} style={champ("200px")} /></label>
          <label>Rôle<br /><Choix valeur={etape.role} libelle="Rôle" options={OPTIONS_ROLES} onChange={(r) => setEtape({ ...etape, role: r })} /></label>
          <label>Seuil (FCFA)<br /><input type="number" min="0" value={etape.seuil} onChange={(ev) => setEtape({ ...etape, seuil: ev.target.value })} style={champ("110px")} /></label>
          <label>Délai (jours ouvrés)<br /><input type="number" min="0" required value={etape.delai} onChange={(ev) => setEtape({ ...etape, delai: ev.target.value })} style={champ("80px")} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter l'étape</button>
        </form>
      )}
    </Carte>
  );
}

function FormCircuit({ envoyer }) {
  const vide = { code: "", libelle: "", procedure: "", source: "", condition: "" };
  const [c, setC] = useState(vide);
  const saisie = (cle, largeur, aide) => (
    <input required={cle === "code" || cle === "libelle"} value={c[cle]} placeholder={aide} onChange={(e) => setC({ ...c, [cle]: e.target.value })} style={champ(largeur)} />
  );
  return (
    <Carte titre="Nouveau circuit du moteur">
      <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("workflows/circuits/", c)).then((ok) => ok && setC(vide)); }}>
        <label>Code<br />{saisie("code", "120px", "achat-materiel")}</label>
        <label>Libellé<br />{saisie("libelle", "220px")}</label>
        <label>Code de la procédure<br />{saisie("procedure", "140px", "facultatif")}</label>
        <label>Source<br />{saisie("source", "140px", "Manuel VIII.1")}</label>
        <label>Condition en clair<br />{saisie("condition", "240px")}</label>
        <button type="submit" style={s.btnPrimaire}>Créer le circuit</button>
      </form>
    </Carte>
  );
}

// ─── Demandes du moteur ───────────────────────────────────────────────────────

function Demandes() {
  const [statut, setStatut] = useState("en_cours");
  const demandes = useDonnees("workflows/demandes/", statut ? { statut } : {});
  const circuits = useDonnees("workflows/circuits/");
  const navigate = useNavigate();
  const [d, setD] = useState({ circuit: "", objet: "", montant: "", description: "" });
  const [erreur, envoyer] = useEnvoi((r) => navigate(`/procedures/demandes/${r.data.id}`));
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Nouvelle demande">
        {erreur && <div style={s.erreur}>{erreur}</div>}
        <Etat ressource={circuits}>
          {(liste) => (
            <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("workflows/demandes/", { ...d, montant: d.montant || 0 })); }}>
              <label>Circuit<br /><Choix valeur={d.circuit} vide="Choisir…" libelle="Circuit" onChange={(circuit) => setD({ ...d, circuit })}
                options={liste.filter((c) => !c.module && c.actif).map((c) => [c.id, c.libelle])} /></label>
              <label>Objet<br /><input required value={d.objet} onChange={(e) => setD({ ...d, objet: e.target.value })} style={champ("240px")} /></label>
              <label>Montant (FCFA)<br /><input type="number" min="0" value={d.montant} onChange={(e) => setD({ ...d, montant: e.target.value })} style={champ("130px")} /></label>
              <label style={{ flex: "1 1 260px" }}>Description<br /><input value={d.description} onChange={(e) => setD({ ...d, description: e.target.value })} style={{ ...s.champ, width: "100%" }} /></label>
              <button type="submit" style={s.btnPrimaire} disabled={!d.circuit}>Soumettre</button>
            </form>
          )}
        </Etat>
      </Carte>
      <Carte titre="Demandes">
        <div style={{ marginBottom: "10px" }}>
          <Choix valeur={statut} vide="Tous les statuts" libelle="Statut" onChange={setStatut}
            options={Object.entries(STATUTS_DEMANDE).map(([code, [libelle]]) => [code, libelle])} />
        </div>
        <Etat ressource={demandes}>
          {(liste) => (
            <Tableau colonnes={["Référence", "Circuit", "Objet", "Montant", "Demandeur", "Statut", "Étape en cours"]} vide="Aucune demande."
              lignes={liste.map((x) => [
                <Link key="r" to={`/procedures/demandes/${x.id}`} style={s.lien}>{x.reference}</Link>,
                x.circuit_libelle, x.objet, fcfa(x.montant), x.demandeur_nom,
                <Pastille key="s" niveau={STATUTS_DEMANDE[x.statut][1]}>{STATUTS_DEMANDE[x.statut][0]}</Pastille>,
                x.etape ? <span key="e">{x.etape.libelle} ({x.etape.role}){x.etape.en_retard && <> <Pastille niveau="rouge">En retard</Pastille></>}</span> : "—",
              ])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

// ─── Délégations et intérims ──────────────────────────────────────────────────

function Delegations({ role }) {
  const delegations = useDonnees("workflows/delegations/");
  const [erreur, envoyer] = useEnvoi(delegations.recharger);
  const direction = role === "direction";
  return (
    <Carte titre="Délégations et intérims datés">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <p style={{ ...s.note, marginTop: 0 }}>Pendant la période, le remplaçant agit aux étapes du rôle du titulaire ; sa signature mentionne pour qui il agit.</p>
      {direction && <FormDelegation envoyer={envoyer} />}
      <Etat ressource={delegations}>
        {(liste) => (
          <Tableau colonnes={["Nature", "Titulaire", "Remplaçant", "Du", "Au", "Motif", ...(direction ? [""] : [])]} vide="Aucune délégation."
            lignes={liste.map((x) => [NATURES[x.nature], x.titulaire_nom, x.remplacant_nom, dateFr(x.debut), dateFr(x.fin), texte(x.motif),
              ...(direction ? [<button key="d" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`workflows/delegations/${x.id}/`))}>Retirer</button>] : [])])} />
        )}
      </Etat>
    </Carte>
  );
}

function FormDelegation({ envoyer }) {
  const choix = useDonnees("workflows/choix/");
  const vide = { nature: "delegation", titulaire: "", remplacant: "", debut: "", fin: "", motif: "" };
  const [d, setD] = useState(vide);
  return (
    <Etat ressource={choix}>
      {(c) => {
        const comptes = c.comptes.map((x) => [x.id, `${x.nom} (${ROLES[x.role] || x.role})`]);
        return (
          <form style={{ ...formLigne, marginBottom: "12px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("workflows/delegations/", d)).then((ok) => ok && setD(vide)); }}>
            <label>Nature<br /><Choix valeur={d.nature} libelle="Nature" options={Object.entries(NATURES)} onChange={(nature) => setD({ ...d, nature })} /></label>
            <label>Titulaire<br /><Choix valeur={d.titulaire} vide="Choisir…" libelle="Titulaire" options={comptes} onChange={(titulaire) => setD({ ...d, titulaire })} /></label>
            <label>Remplaçant<br /><Choix valeur={d.remplacant} vide="Choisir…" libelle="Remplaçant" options={comptes} onChange={(remplacant) => setD({ ...d, remplacant })} /></label>
            <label>Du<br /><input type="date" required value={d.debut} onChange={(e) => setD({ ...d, debut: e.target.value })} style={s.champ} /></label>
            <label>Au<br /><input type="date" required value={d.fin} onChange={(e) => setD({ ...d, fin: e.target.value })} style={s.champ} /></label>
            <label>Motif<br /><input value={d.motif} onChange={(e) => setD({ ...d, motif: e.target.value })} style={champ("200px")} /></label>
            <button type="submit" style={s.btnPrimaire} disabled={!d.titulaire || !d.remplacant}>Enregistrer</button>
          </form>
        );
      }}
    </Etat>
  );
}

// ─── Modèles de documents (M20-07) ────────────────────────────────────────────

function Modeles({ role }) {
  const modeles = useDonnees("workflows/modeles/");
  const [erreur, envoyer] = useEnvoi(modeles.recharger);
  const [edite, setEdite] = useState(null);
  const peut = ROLES_PARAMETRAGE.includes(role);
  const enregistrer = (e) => {
    e.preventDefault();
    envoyer(edite.id ? api.patch(`workflows/modeles/${edite.id}/`, edite) : api.post("workflows/modeles/", edite)).then((ok) => ok && setEdite(null));
  };
  return (
    <Carte titre="Modèles de documents">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <p style={{ ...s.note, marginTop: 0 }}>
        Les champs à remplir s'écrivent entre doubles accolades, par exemple {"{{objet}}"}. Ouvert depuis une demande, le document reprend
        sa référence, son objet, son montant, le demandeur et les signataires ({"{{signataire_1}}"}, {"{{signataire_2}}"}…).
      </p>
      {peut && !edite && <button type="button" style={{ ...s.btnSecondaire, marginBottom: "10px" }} onClick={() => setEdite({ code: "", titre: "", annexe: "", corps: "" })}>Nouveau modèle</button>}
      {edite && (
        <form onSubmit={enregistrer} style={{ display: "grid", gap: "8px", marginBottom: "12px", fontSize: "13px" }}>
          <div style={formLigne}>
            <label>Code<br /><input required value={edite.code} onChange={(e) => setEdite({ ...edite, code: e.target.value })} style={champ("140px")} /></label>
            <label>Titre<br /><input required value={edite.titre} onChange={(e) => setEdite({ ...edite, titre: e.target.value })} style={champ("240px")} /></label>
            <label>Annexe du manuel<br /><input value={edite.annexe} onChange={(e) => setEdite({ ...edite, annexe: e.target.value })} style={champ("140px")} /></label>
          </div>
          <textarea required rows={10} aria-label="Corps du modèle" value={edite.corps} onChange={(e) => setEdite({ ...edite, corps: e.target.value })}
            style={{ ...s.champ, width: "100%", fontFamily: "monospace" }} />
          <div style={{ display: "flex", gap: "8px" }}>
            <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
            <button type="button" style={s.btnSecondaire} onClick={() => setEdite(null)}>Annuler</button>
          </div>
        </form>
      )}
      <Etat ressource={modeles}>
        {(liste) => (
          <Tableau colonnes={["Modèle", "Annexe", "Champs à remplir", ""]} vide="Aucun modèle."
            lignes={liste.map((m) => [m.titre, texte(m.annexe), m.champs.join(", "),
              <span key="a" style={{ whiteSpace: "nowrap" }}>
                <Link to={`/procedures/modeles/${m.id}/imprimer`} style={s.lien}>Générer</Link>
                {peut && <button type="button" style={btnLigne} onClick={() => setEdite(m)}>Modifier</button>}
              </span>])} />
        )}
      </Etat>
    </Carte>
  );
}

// ─── Indicateurs de contrôle interne (M20-08) ─────────────────────────────────

function Indicateurs() {
  const indicateurs = useDonnees("workflows/indicateurs/");
  return (
    <Carte titre="Circuits du moteur">
      <Etat ressource={indicateurs}>
        {(liste) => (
          <Tableau colonnes={["Circuit", "Demandes", "En cours", "Délai moyen de traitement", "Rejets", "Dossiers bloqués"]} vide="Aucun circuit du moteur."
            lignes={liste.map((i) => [i.libelle, i.demandes, i.en_cours, i.delai_moyen === null ? "—" : `${String(i.delai_moyen).replace(".", ",")} j`,
              i.rejets, i.bloquees ? <Pastille key="b" niveau="rouge">{i.bloquees}</Pastille> : 0])} />
        )}
      </Etat>
      <p style={{ ...s.note, marginBottom: 0 }}>Délai en jours calendaires, de la demande à sa clôture. Un dossier est bloqué quand son étape en cours a dépassé son délai.</p>
    </Carte>
  );
}

// ─── Journal d'audit (M20-05) ─────────────────────────────────────────────────

function JournalAudit() {
  const [filtres, setFiltres] = useState({ compte: "", chemin: "", du: "", au: "" });
  const liste = useListePaginee("workflows/journal/", { params: Object.fromEntries(Object.entries(filtres).filter(([, v]) => v)) });
  const filtre = (cle, type = "text") => (
    <input type={type} value={filtres[cle]} aria-label={cle} onChange={(e) => setFiltres({ ...filtres, [cle]: e.target.value })} style={champ("140px")} />
  );
  return (
    <Carte titre="Journal d'audit">
      <p style={{ ...s.note, marginTop: 0 }}>Chaque écriture d'un compte connecté, sur toute la plateforme. Ce journal ne se modifie ni ne se supprime.</p>
      <div style={{ ...formLigne, marginBottom: "10px" }}>
        <label>Compte<br />{filtre("compte")}</label>
        <label>Adresse contient<br />{filtre("chemin")}</label>
        <label>Du<br />{filtre("du", "date")}</label>
        <label>Au<br />{filtre("au", "date")}</label>
      </div>
      <Etat ressource={{ ...liste, data: liste.lignes }}>
        {(lignes) => (
          <Tableau colonnes={["Date", "Compte", "Action", "Réponse", "Adresse IP", "Navigateur", "Valeurs"]} vide="Aucune écriture."
            lignes={lignes.map((j) => [dateHeure(j.date), j.compte_nom, `${j.methode} ${j.chemin}`, j.statut, texte(j.ip),
              <span key="n" title={j.navigateur} style={{ display: "inline-block", maxWidth: "160px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{texte(j.navigateur)}</span>,
              j.avant || j.apres ? (
                <details key="v">
                  <summary style={{ cursor: "pointer" }}>{texte(j.objet)}</summary>
                  <pre style={{ fontSize: "11px", whiteSpace: "pre-wrap", maxWidth: "420px" }}>{JSON.stringify({ avant: j.avant, apres: j.apres }, null, 1)}</pre>
                </details>
              ) : "—"])} />
        )}
      </Etat>
      <Pagination page={liste.page} pages={liste.pages} total={liste.total} taille={TAILLE_PAGE} libelle="écriture" onChange={liste.setPage} />
    </Carte>
  );
}
