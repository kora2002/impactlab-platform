import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CATEGORIES_CONTENU, NIVEAU_STATUT, ROLES_REDACTION, ROLES_VALIDATION, STATUTS, TYPES, UNITES } from "./outils";

const ONGLETS = [
  { id: "propositions", libelle: "Propositions", Contenu: Liste },
  { id: "modeles", libelle: "Modèles par bailleur", Contenu: Modeles },
  { id: "bibliotheque", libelle: "Bibliothèque", Contenu: Bibliotheque },
];

// Formulation des propositions aux bailleurs (IMPACT'LAB 360, module M29). L'onglet vit dans l'adresse.
export default function Propositions() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Propositions aux bailleurs</h1>
          <p style={s.sousTitre}>Notes conceptuelles et propositions techniques et financières, de la rédaction à la décision du bailleur</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des propositions" />
      </div>
      <Contenu peutRediger={ROLES_REDACTION.includes(role)} peutTenir={ROLES_VALIDATION.includes(role)} />
    </div>
  );
}

const NOUVELLE = { intitule: "", type: "complete", bailleur: "", programme: "", modele: "", appel: "", date_limite: "" };

function Liste({ peutRediger }) {
  const [statut, setStatut] = useState("");
  const ressource = useDonnees("propositions/propositions/", statut ? { statut } : undefined);
  return (
    <div>
      {peutRediger && <Nouvelle />}
      <Carte>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Statut<br />
          <Choix valeur={statut} vide="Tous" libelle="Statut des propositions" options={Object.entries(STATUTS)} onChange={setStatut} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(propositions) => (
              <Tableau vide="Aucune proposition." colonnes={["Référence", "Intitulé", "Bailleur", "Date limite", "Demandé (FCFA)", "Rédacteur", "Statut"]}
                lignes={propositions.map((p) => [<Link key="r" to={`/propositions/${p.id}`} style={s.lien}>{p.reference}</Link>, p.intitule, p.bailleur_nom,
                  dateFr(p.date_limite), fcfa(p.demande), texte(p.redacteur_nom), <Pastille key="s" niveau={NIVEAU_STATUT[p.statut]}>{p.statut_libelle}</Pastille>])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

function Nouvelle() {
  const navigate = useNavigate();
  const choix = useDonnees("propositions/choix/");
  const modeles = useDonnees("propositions/modeles/");
  const [form, setForm] = useState(NOUVELLE);
  const [erreur, setErreur] = useState("");
  const creer = (e) => {
    e.preventDefault();
    api.post("propositions/propositions/", { ...form, modele: form.modele || null, date_limite: form.date_limite || null })
      .then((res) => navigate(`/propositions/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const c = choix.data || { bailleurs: [], programmes: [] };
  return (
    <Carte titre="Nouvelle proposition" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        <label>Intitulé<br /><input required value={form.intitule} onChange={(e) => setForm({ ...form, intitule: e.target.value })} style={{ ...s.champ, minWidth: "240px" }} /></label>
        <label>Type<br /><Choix valeur={form.type} libelle="Type" options={Object.entries(TYPES)} onChange={(type) => setForm({ ...form, type })} /></label>
        <label>Bailleur<br /><Choix valeur={form.bailleur} vide="Choisir…" libelle="Bailleur" options={c.bailleurs.map((b) => [b.id, b.nom])}
          onChange={(bailleur) => setForm({ ...form, bailleur, modele: "" })} /></label>
        <label>Programme<br /><Choix valeur={form.programme} vide="Choisir…" libelle="Programme" options={c.programmes.map((p) => [p.id, p.nom])}
          onChange={(programme) => setForm({ ...form, programme })} /></label>
        <label>Modèle<br /><Choix valeur={form.modele} vide="Sections standard" libelle="Modèle"
          options={(modeles.data || []).filter((m) => !m.bailleur || String(m.bailleur) === String(form.bailleur)).map((m) => [m.id, m.nom])}
          onChange={(modele) => setForm({ ...form, modele })} /></label>
        <label>Référence de l'appel<br /><input value={form.appel} onChange={(e) => setForm({ ...form, appel: e.target.value })} style={s.champ} /></label>
        <label>Date limite<br /><input type="date" value={form.date_limite} onChange={(e) => setForm({ ...form, date_limite: e.target.value })} style={s.champ} /></label>
        <button type="submit" style={s.btnPrimaire}>Créer</button>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>Les sections viennent du modèle choisi, sinon des huit sections standard du cahier des charges.</div>
    </Carte>
  );
}

function Modeles({ peutTenir }) {
  const ressource = useDonnees("propositions/modeles/");
  const choix = useDonnees("propositions/choix/");
  const [form, setForm] = useState({ nom: "", bailleur: "", langue: "fr", plafond_indirects: "", criteres: "" });
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then(() => { setErreur(""); ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  const creer = (e) => {
    e.preventDefault();
    envoyer(api.post("propositions/modeles/", { ...form, bailleur: form.bailleur || null, plafond_indirects: form.plafond_indirects || null }))
      .then((ok) => ok && setForm({ nom: "", bailleur: "", langue: "fr", plafond_indirects: "", criteres: "" }));
  };
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {peutTenir && (
        <Carte titre="Nouveau modèle" style={{ marginBottom: "1rem" }}>
          <form onSubmit={creer} style={formLigne}>
            <label>Nom<br /><input required value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} style={s.champ} /></label>
            <label>Bailleur<br /><Choix valeur={form.bailleur} vide="Tous les bailleurs" libelle="Bailleur" options={(choix.data?.bailleurs || []).map((b) => [b.id, b.nom])}
              onChange={(bailleur) => setForm({ ...form, bailleur })} /></label>
            <label>Langue<br /><Choix valeur={form.langue} libelle="Langue" options={[["fr", "Français"], ["en", "Anglais"]]} onChange={(langue) => setForm({ ...form, langue })} /></label>
            <label>Frais indirects maximum (%)<br /><input type="number" min="0" max="100" step="0.01" value={form.plafond_indirects}
              onChange={(e) => setForm({ ...form, plafond_indirects: e.target.value })} style={{ ...s.champ, width: "100px" }} /></label>
            <label>Critères de conformité (un par ligne)<br /><textarea value={form.criteres} onChange={(e) => setForm({ ...form, criteres: e.target.value })}
              rows={2} style={{ ...s.champ, minWidth: "260px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Créer</button>
          </form>
        </Carte>
      )}
      <Etat ressource={ressource}>
        {(modeles) => (modeles.length ? modeles.map((m) => <Modele key={m.id} m={m} peutTenir={peutTenir} envoyer={envoyer} />)
          : <Carte><p style={s.note}>Aucun modèle : les propositions reçoivent les sections standard.</p></Carte>)}
      </Etat>
    </div>
  );
}

function Modele({ m, peutTenir, envoyer }) {
  const vide = { titre: "", consigne: "", limite: "", unite: "mots" };
  const [form, setForm] = useState(vide);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("propositions/sections-modele/", { ...form, modele: m.id, limite: form.limite || null, ordre: m.sections.length + 1 }))
      .then((ok) => ok && setForm(vide));
  };
  const details = [m.bailleur_nom || "Tous les bailleurs", m.langue === "en" ? "anglais" : "français",
    m.plafond_indirects !== null ? `frais indirects ≤ ${m.plafond_indirects} %` : null].filter(Boolean).join(" · ");
  return (
    <Carte titre={`${m.nom} — ${details}`} style={{ marginBottom: "1rem" }}>
      <Tableau vide="Aucune section." colonnes={["N°", "Section", "Consigne", "Limite", ""]}
        lignes={m.sections.map((sec) => [sec.ordre, sec.titre, texte(sec.consigne), sec.limite ? `${sec.limite} ${UNITES[sec.unite]}` : "—",
          peutTenir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`propositions/sections-modele/${sec.id}/`))}>Retirer</button> : ""])} />
      {m.criteres && <div style={{ ...s.note, marginTop: "8px" }}>Critères : {m.criteres.split("\n").filter(Boolean).join(" · ")}</div>}
      {peutTenir && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Section<br /><input required value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} style={s.champ} /></label>
          <label>Consigne<br /><input value={form.consigne} onChange={(e) => setForm({ ...form, consigne: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Limite<br /><input type="number" min="1" value={form.limite} onChange={(e) => setForm({ ...form, limite: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
          <label>Unité<br /><Choix valeur={form.unite} libelle="Unité" options={Object.entries(UNITES)} onChange={(unite) => setForm({ ...form, unite })} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter la section</button>
        </form>
      )}
    </Carte>
  );
}

function Bibliotheque({ peutTenir }) {
  const [categorie, setCategorie] = useState("");
  const ressource = useDonnees("propositions/contenus/", categorie ? { categorie } : undefined);
  const vide = { titre: "", categorie: "presentation", texte: "" };
  const [form, setForm] = useState(vide);
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then(() => { setErreur(""); ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  const creer = (e) => {
    e.preventDefault();
    envoyer(api.post("propositions/contenus/", form)).then((ok) => ok && setForm(vide));
  };
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {peutTenir && (
        <Carte titre="Nouveau contenu" style={{ marginBottom: "1rem" }}>
          <form onSubmit={creer} style={formLigne}>
            <label>Titre<br /><input required value={form.titre} onChange={(e) => setForm({ ...form, titre: e.target.value })} style={s.champ} /></label>
            <label>Catégorie<br /><Choix valeur={form.categorie} libelle="Catégorie" options={Object.entries(CATEGORIES_CONTENU)} onChange={(c) => setForm({ ...form, categorie: c })} /></label>
            <label style={{ flex: "1 1 320px" }}>Texte<br /><textarea required value={form.texte} onChange={(e) => setForm({ ...form, texte: e.target.value })}
              rows={3} style={{ ...s.champ, width: "100%" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Ajouter</button>
          </form>
        </Carte>
      )}
      <Carte>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Catégorie<br />
          <Choix valeur={categorie} vide="Toutes" libelle="Catégorie" options={Object.entries(CATEGORIES_CONTENU)} onChange={setCategorie} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(contenus) => (
              <Tableau vide="La bibliothèque est vide." colonnes={["Titre", "Catégorie", "Texte", "Mis à jour", ""]}
                lignes={contenus.map((c) => [c.titre, c.categorie_libelle,
                  <Saisie key={`t${c.id}${c.texte}`} type="text" valeur={c.texte} largeur={380} peutEcrire={peutTenir} libelle={`Texte de ${c.titre}`}
                    onSauve={(t) => envoyer(api.patch(`propositions/contenus/${c.id}/`, { texte: t }))} />,
                  dateFr(c.mis_a_jour),
                  peutTenir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`propositions/contenus/${c.id}/`))}>Supprimer</button> : ""])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}
