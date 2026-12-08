import { useState } from "react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, fcfa } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CATEGORIES_BIEN, SORTIES, TYPES_RESSOURCE, dateHeure, useEnvoi } from "./outils";

// ─── Stocks (M19-04) : fiches de stock, entrées, sorties avec bon, seuil d'alerte ────────────────────

const ARTICLE = { designation: "", unite: "unité", seuil: "0" };

export function Stocks({ secretariat }) {
  const articles = useDonnees("logistique/articles/");
  const [choisi, setChoisi] = useState(null);
  const [form, setForm] = useState(ARTICLE);
  const [erreur, envoyer] = useEnvoi(articles.recharger);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte titre="Fiches de stock">
        <Etat ressource={articles}>
          {(liste) => (
            <Tableau vide="Aucun article suivi en stock." colonnes={["Article", "Unité", "Entrées", "Sorties", "Solde", "Seuil d'alerte", "État"]}
              lignes={liste.map((a) => [<button key="a" type="button" style={{ ...s.lien, background: "none", border: 0, padding: 0, cursor: "pointer" }} onClick={() => setChoisi(a.id)}>{a.designation}</button>,
                a.unite, a.entrees, a.sorties, <strong key="s">{a.solde}</strong>, a.seuil,
                a.alerte ? <Pastille key="e" niveau="rouge">À réapprovisionner</Pastille> : <Pastille key="e" niveau="vert">Suffisant</Pastille>])} />
          )}
        </Etat>
        {secretariat && (
          <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("logistique/articles/", form)).then((r) => r && setForm(ARTICLE)); }}>
            <label>Nouvel article<br /><input required maxLength={200} value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <label>Unité<br /><input required maxLength={30} value={form.unite} onChange={(e) => setForm({ ...form, unite: e.target.value })} style={{ ...s.champ, width: "100px" }} /></label>
            <label>Seuil d'alerte<br /><input type="number" min="0" required value={form.seuil} onChange={(e) => setForm({ ...form, seuil: e.target.value })} style={{ ...s.champ, width: "100px" }} /></label>
            <button type="submit" style={s.btnSecondaire}>Créer la fiche</button>
          </form>
        )}
      </Carte>
      {choisi && <FicheStock key={choisi} id={choisi} secretariat={secretariat} onChange={articles.recharger} />}
    </div>
  );
}

function FicheStock({ id, secretariat, onChange }) {
  const fiche = useDonnees(`logistique/articles/${id}/`);
  const vide = { sens: "sortie", quantite: "", date: aujourdHui(), tiers: "", motif: "" };
  const [form, setForm] = useState(vide);
  const [erreur, envoyer] = useEnvoi(() => { fiche.recharger(); onChange(); });
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  return (
    <Etat ressource={fiche}>
      {(a) => (
        <Carte titre={`Fiche de stock : ${a.designation} — solde ${a.solde} ${a.unite}`}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          {secretariat && (
            <form style={{ ...formLigne, marginBottom: "10px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("logistique/mouvements/", { ...form, article: id })).then((r) => r && setForm(vide)); }}>
              <label>Mouvement<br /><Choix valeur={form.sens} libelle="Entrée ou sortie" options={[["entree", "Entrée"], ["sortie", "Sortie (bon de sortie)"]]} onChange={changer("sens")} /></label>
              <label>Quantité<br /><input type="number" min="1" required value={form.quantite} onChange={changer("quantite")} style={{ ...s.champ, width: "90px" }} /></label>
              <label>Date<br /><input type="date" required value={form.date} onChange={changer("date")} style={s.champ} /></label>
              <label>{form.sens === "entree" ? "Fournisseur ou provenance" : "Bénéficiaire"}<br /><input maxLength={200} value={form.tiers} onChange={changer("tiers")} style={s.champ} /></label>
              <label>Motif<br /><input maxLength={300} value={form.motif} onChange={changer("motif")} style={{ ...s.champ, minWidth: "200px" }} /></label>
              <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
            </form>
          )}
          <Tableau vide="Aucun mouvement." colonnes={["Date", "Mouvement", "Bon de sortie", "Quantité", "Fournisseur ou bénéficiaire", "Motif", "Saisi par"]}
            lignes={a.mouvements.map((m) => [dateFr(m.date), m.sens_libelle, texte(m.numero), m.sens === "sortie" ? -m.quantite : m.quantite,
              texte(m.tiers), texte(m.motif), texte(m.auteur_nom)])} />
        </Carte>
      )}
    </Etat>
  );
}

// ─── Immobilisations (M19-05) : registre, code, affectation, sortie ──────────────────────────────────

const BIEN = { designation: "", categorie: "informatique", numero_serie: "", date_acquisition: aujourdHui(), valeur: "", site: "Siège",
  affecte_a: "", sortie: "", date_sortie: "", note: "" };

export function Immobilisations({ secretariat }) {
  const biens = useDonnees("logistique/immobilisations/");
  const [enService, setEnService] = useState(true);
  const [edition, setEdition] = useState(null);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {secretariat && <FormBien key={edition?.id || "nouveau"} bien={edition} onFini={() => { setEdition(null); biens.recharger(); }} />}
      <Carte titre="Registre des immobilisations">
        <label style={{ fontSize: "13px", display: "inline-flex", gap: "6px", alignItems: "center", marginBottom: "10px" }}>
          <input type="checkbox" checked={enService} onChange={(e) => setEnService(e.target.checked)} /> Biens en service seulement
        </label>
        <Etat ressource={biens}>
          {(liste) => (
            <Tableau vide="Aucun bien au registre." colonnes={["Code", "Désignation", "Catégorie", "Site", "Affecté à", "Acquis le", "Valeur (FCFA)", "État", ""]}
              lignes={liste.filter((b) => !enService || !b.sortie).map((b) => [b.code, `${b.designation}${b.numero_serie ? ` (${b.numero_serie})` : ""}`,
                b.categorie_libelle, b.site, texte(b.affecte_a_nom), dateFr(b.date_acquisition), fcfa(b.valeur),
                b.sortie ? <Pastille key="e">{b.sortie_libelle} le {dateFr(b.date_sortie)}</Pastille> : <Pastille key="e" niveau="vert">En service</Pastille>,
                secretariat ? <button key="m" type="button" style={btnLigne} onClick={() => setEdition(b)}>Modifier</button> : ""])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function FormBien({ bien, onFini }) {
  const comptes = useDonnees("logistique/comptes/");
  const [form, setForm] = useState(bien ? Object.fromEntries(Object.keys(BIEN).map((cle) => [cle, bien[cle] ?? ""])) : BIEN);
  const [erreur, envoyer] = useEnvoi(onFini);
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  const enregistrer = (e) => {
    e.preventDefault();
    const corps = { ...form, valeur: form.valeur || 0, affecte_a: form.affecte_a || null, date_sortie: form.date_sortie || null };
    envoyer(bien ? api.patch(`logistique/immobilisations/${bien.id}/`, corps) : api.post("logistique/immobilisations/", corps));
  };
  return (
    <Carte titre={bien ? `Modifier ${bien.code}` : "Inscrire un bien au registre"}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={enregistrer} style={{ display: "grid", gap: "10px" }}>
        <div style={formLigne}>
          <label>Désignation<br /><input required maxLength={200} value={form.designation} onChange={changer("designation")} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Catégorie<br /><Choix valeur={form.categorie} libelle="Catégorie" options={Object.entries(CATEGORIES_BIEN)} onChange={changer("categorie")} /></label>
          <label>N° de série<br /><input maxLength={100} value={form.numero_serie} onChange={changer("numero_serie")} style={s.champ} /></label>
          <label>Acquis le<br /><input type="date" required value={form.date_acquisition} onChange={changer("date_acquisition")} style={s.champ} /></label>
          <label>Valeur (FCFA)<br /><input type="number" min="0" value={form.valeur} onChange={changer("valeur")} style={{ ...s.champ, width: "130px" }} /></label>
        </div>
        <div style={formLigne}>
          <label>Site<br /><input required maxLength={100} value={form.site} onChange={changer("site")} style={s.champ} /></label>
          <label>Affecté à<br /><Choix valeur={form.affecte_a} vide="Personne" libelle="Affecté à" options={(comptes.data || []).map((c) => [c.id, c.nom])} onChange={changer("affecte_a")} /></label>
          {bien && <label>Sortie du registre<br /><Choix valeur={form.sortie} vide="En service" libelle="Sortie du registre" options={Object.entries(SORTIES)}
            onChange={(sortie) => setForm({ ...form, sortie, date_sortie: sortie ? form.date_sortie : "" })} /></label>}
          {bien && form.sortie && <label>Date de sortie<br /><input type="date" required value={form.date_sortie} onChange={changer("date_sortie")} style={s.champ} /></label>}
          <label>Note<br /><input maxLength={300} value={form.note} onChange={changer("note")} style={{ ...s.champ, minWidth: "200px" }} /></label>
          <button type="submit" style={s.btnPrimaire}>{bien ? "Enregistrer" : "Inscrire"}</button>
          {bien && <button type="button" style={s.btnSecondaire} onClick={onFini}>Annuler</button>}
        </div>
      </form>
      {!bien && <div style={{ ...s.note, marginTop: "8px" }}>Le code (IM, l'année, le rang) est attribué à l'inscription : reportez-le sur l'étiquette du bien.</div>}
    </Carte>
  );
}

// ─── Véhicules, salles et équipements (M19-07) : réservations sans chevauchement ─────────────────────

const RESERVATION = { ressource: "", debut: "", fin: "", objet: "" };
const RESSOURCE = { nom: "", type: "vehicule", description: "" };

export function Reservations({ secretariat }) {
  const { utilisateur } = useAuth();
  const ressources = useDonnees("logistique/ressources/");
  const reservations = useDonnees("logistique/reservations/");
  const [form, setForm] = useState(RESERVATION);
  const [nouvelle, setNouvelle] = useState(RESSOURCE);
  const [erreur, envoyer] = useEnvoi(() => { reservations.recharger(); ressources.recharger(); });
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  const reserver = (e) => {
    e.preventDefault();
    const corps = { ...form, debut: new Date(form.debut).toISOString(), fin: new Date(form.fin).toISOString() };
    envoyer(api.post("logistique/reservations/", corps)).then((r) => r && setForm(RESERVATION));
  };
  const actives = (ressources.data || []).filter((r) => r.active);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte titre="Réserver un véhicule, une salle ou un équipement">
        <form onSubmit={reserver} style={formLigne}>
          <label>Ressource<br /><Choix valeur={form.ressource} vide="Choisir…" libelle="Ressource" options={actives.map((r) => [r.id, `${r.nom} (${r.type_libelle})`])} onChange={changer("ressource")} /></label>
          <label>Du<br /><input type="datetime-local" required value={form.debut} onChange={changer("debut")} style={s.champ} /></label>
          <label>Au<br /><input type="datetime-local" required min={form.debut} value={form.fin} onChange={changer("fin")} style={s.champ} /></label>
          <label>Objet<br /><input required maxLength={300} value={form.objet} onChange={changer("objet")} style={{ ...s.champ, minWidth: "240px" }} /></label>
          <button type="submit" style={s.btnPrimaire}>Réserver</button>
        </form>
      </Carte>
      <Carte titre="Réservations en cours et à venir">
        <Etat ressource={reservations}>
          {(liste) => (
            <Tableau vide="Aucune réservation à venir." colonnes={["Ressource", "Du", "Au", "Objet", "Demandeur", ""]}
              lignes={liste.map((r) => [r.ressource_nom, dateHeure(r.debut), dateHeure(r.fin), r.objet, r.demandeur_nom,
                secretariat || r.demandeur === utilisateur?.id
                  ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`logistique/reservations/${r.id}/`))}>Annuler</button> : ""])} />
          )}
        </Etat>
      </Carte>
      {secretariat && (
        <Carte titre="Parc automobile, salles et équipements">
          <Etat ressource={ressources}>
            {(liste) => (
              <Tableau vide="Aucune ressource." colonnes={["Ressource", "Type", "Description", "Réservable", ""]}
                lignes={liste.map((r) => [r.nom, r.type_libelle, texte(r.description), r.active ? "Oui" : "Non",
                  <button key="a" type="button" style={btnLigne} onClick={() => envoyer(api.patch(`logistique/ressources/${r.id}/`, { active: !r.active }))}>{r.active ? "Retirer" : "Remettre"}</button>])} />
            )}
          </Etat>
          <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("logistique/ressources/", nouvelle)).then((r) => r && setNouvelle(RESSOURCE)); }}>
            <label>Nom<br /><input required maxLength={200} value={nouvelle.nom} onChange={(e) => setNouvelle({ ...nouvelle, nom: e.target.value })} style={s.champ} placeholder="Toyota Hilux 1234 AB 01" /></label>
            <label>Type<br /><Choix valeur={nouvelle.type} libelle="Type de ressource" options={Object.entries(TYPES_RESSOURCE)} onChange={(type) => setNouvelle({ ...nouvelle, type })} /></label>
            <label>Description<br /><input maxLength={300} value={nouvelle.description} onChange={(e) => setNouvelle({ ...nouvelle, description: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <button type="submit" style={s.btnSecondaire}>Ajouter</button>
          </form>
        </Carte>
      )}
    </div>
  );
}
