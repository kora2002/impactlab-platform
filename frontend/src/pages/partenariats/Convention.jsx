import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Depot, Fichier } from "../consultants/ui";
import { Alertes } from "../opportunites/ui";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { NIVEAU_STATUT, RISQUES, ROLES_FINANCES, ROLES_SAISIE, TYPES_CONVENTION, TYPES_OBLIGATION } from "./outils";

const PARTIES = [
  { id: "convention", libelle: "Convention", Contenu: Texte },
  { id: "obligations", libelle: "Obligations", Contenu: Obligations },
  { id: "avenants", libelle: "Avenants", Contenu: Avenants },
  { id: "tranches", libelle: "Tranches", Contenu: Tranches },
];

// Fiche d'une convention (M31-03, M31-04) : circuit de signature, clauses, obligations, avenants et tranches de sous-subvention.
export default function Convention() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const ressource = useDonnees(`partenariats/conventions/${id}/`);
  const choix = useDonnees("partenariats/choix/");
  const [partie, setPartie] = useState("convention");
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const { Contenu } = PARTIES.find((p) => p.id === partie);
  return (
    <div>
      <Link to="/partenariats?onglet=conventions" style={s.lien}>← Conventions</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(c) => {
          const parties = c.type === "sous_subvention" ? PARTIES : PARTIES.filter((p) => p.id !== "tranches");
          const risque = c.niveau_risque && RISQUES[c.niveau_risque];
          return (
            <div>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{c.reference} · {c.objet}</h1>
                  <p style={s.sousTitre}>{c.type_libelle} avec <Link to={`/partenariats/partenaires/${c.partenaire}`} style={s.lien}>{c.partenaire_nom}</Link>
                    {c.montant ? ` · ${fcfa(c.montant)} FCFA` : ""}{c.date_debut ? ` · du ${dateFr(c.date_debut)} au ${dateFr(c.date_fin)}` : ""}
                    {risque ? " · capacités : " : ""}{risque && <Pastille niveau={risque[1]}>{risque[0]}</Pastille>}</p>
                </div>
                <Alertes liste={c.alertes} />
              </div>
              <Circuit c={c} utilisateur={utilisateur} envoyer={envoyer} />
              <div style={{ margin: "1rem 0" }}>
                <Onglets onglets={parties} actif={partie} onChange={setPartie} label="Parties de la convention" />
              </div>
              <Contenu c={c} role={utilisateur?.role} envoyer={envoyer} choix={choix.data || { projets: [], opportunites: [] }} />
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

// ─── Circuit de signature ─────────────────────────────────────────────────────

function Circuit({ c, utilisateur, envoyer }) {
  const [commentaire, setCommentaire] = useState("");
  const role = utilisateur?.role;
  const agir = (action) => envoyer(api.post(`partenariats/conventions/${c.id}/${action}/`, { commentaire })).then((ok) => ok && setCommentaire(""));
  const bouton = (libelle, action, primaire = false) => (
    <button key={action} type="button" style={primaire ? s.btnPrimaire : s.btnSecondaire} onClick={() => agir(action)}>{libelle}</button>
  );
  const actions = [];
  if (c.statut === "brouillon" && ROLES_SAISIE.includes(role)) actions.push(bouton("Soumettre au RAF", "soumettre", true));
  if (c.statut === "raf" && ROLES_FINANCES.includes(role)) actions.push(bouton("Viser", "viser", true), bouton("Renvoyer", "renvoyer"));
  if (c.statut === "de" && role === "direction") actions.push(bouton(c.montant > c.seuil_pca ? "Signer (DE), puis deuxième signature" : "Signer", "signer", true), bouton("Renvoyer", "renvoyer"));
  if (c.statut === "pca" && role === "direction") {
    if (c.premier_signataire !== utilisateur.id) actions.push(bouton("Deuxième signature (PCA)", "signer", true));
    actions.push(bouton("Renvoyer", "renvoyer"));
  }
  if (c.statut === "signee" && role === "direction") actions.push(bouton("Résilier", "resilier"));
  return (
    <Carte titre="Circuit de signature">
      <div style={{ display: "flex", gap: "12px", alignItems: "center", flexWrap: "wrap", marginBottom: "10px" }}>
        <Pastille niveau={NIVEAU_STATUT[c.statut]}>{c.statut_libelle}</Pastille>
        <span style={s.note}>Responsable → visa du RAF → signature de la DE{c.montant > c.seuil_pca ? ` → deuxième signature (PCA), au-delà de ${fcfa(c.seuil_pca)} FCFA` : ""}</span>
      </div>
      {c.statut === "pca" && c.premier_signataire === utilisateur?.id && <p style={s.note}>Vous avez signé pour la DE : la deuxième signature revient à une autre personne de la Direction.</p>}
      {c.statut === "brouillon" && c.partenaire_etape && ["identification", "diligence", "capacites"].includes(c.partenaire_etape) && (
        <div style={{ ...s.avertissement, marginBottom: "10px" }}>Le partenaire n'a pas terminé la diligence et l'évaluation des capacités : la soumission sera refusée.</div>
      )}
      {actions.length > 0 && (
        <div style={formLigne}>
          <label>Commentaire ou motif<br /><input value={commentaire} onChange={(e) => setCommentaire(e.target.value)} style={{ ...s.champ, minWidth: "260px" }} /></label>
          {actions}
        </div>
      )}
      {c.statut === "signee" && <div style={{ ...s.succes, marginTop: "10px" }}>Signée le {dateFr(c.date_signature)}.</div>}
      {c.statut === "resiliee" && <div style={{ ...s.avertissement, marginTop: "10px" }}>Résiliée : {texte(c.motif_resiliation)}</div>}
      {c.visas.length > 0 && (
        <div style={{ marginTop: "12px" }}>
          <Tableau colonnes={["Date", "Étape", "Décision", "Par", "Commentaire"]}
            lignes={c.visas.map((v) => [dateFr(v.date), v.etape, v.decision, texte(v.auteur), texte(v.commentaire)])} />
        </div>
      )}
    </Carte>
  );
}

// ─── Convention : champs, clauses, scan signé ─────────────────────────────────

function Texte({ c, role, envoyer, choix }) {
  const modeles = useDonnees("partenariats/modeles/");
  const [clauses, setClauses] = useState(c.clauses);
  const brouillon = c.statut === "brouillon" && ROLES_SAISIE.includes(role);
  const maj = (corps) => envoyer(api.patch(`partenariats/conventions/${c.id}/`, corps));
  const deposer = (f) => {
    const donnees = new FormData();
    donnees.append("fichier", f);
    maj(donnees);
  };
  const champ = (nom, libelle, type, afficher) => (
    <Ligne libelle={libelle}>
      <Saisie key={`${nom}${c[nom]}`} type={type} valeur={c[nom]} largeur={type === "text" ? 260 : 150} afficher={afficher} peutEcrire={brouillon} libelle={libelle}
        onSauve={(v) => maj({ [nom]: v === "" ? (type === "number" ? 0 : type === "date" ? null : "") : v })} />
    </Ligne>
  );
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
      <Carte titre="La convention">
        {champ("objet", "Objet", "text")}
        <Ligne libelle="Type"><Choix valeur={c.type} libelle="Type" peutEcrire={brouillon} options={Object.entries(TYPES_CONVENTION)} onChange={(type) => maj({ type })} /></Ligne>
        {champ("montant", "Montant (FCFA)", "number", fcfa)}
        {champ("date_debut", "Début", "date", dateFr)}
        {champ("date_fin", "Fin", "date", dateFr)}
        <Ligne libelle="Projet"><Choix valeur={c.projet ?? ""} vide="Aucun" libelle="Projet" peutEcrire={brouillon} options={choix.projets.map((p) => [p.id, p.nom])} onChange={(v) => maj({ projet: v || null })} /></Ligne>
        {c.type === "consortium" && (
          <Ligne libelle="Opportunité (M30)">
            <Choix valeur={c.opportunite ?? ""} vide="Aucune" libelle="Opportunité" peutEcrire={brouillon} options={choix.opportunites.map((o) => [o.id, o.nom])} onChange={(v) => maj({ opportunite: v || null })} />
          </Ligne>
        )}
        <Ligne libelle="Convention signée (scan)">
          <span style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}>
            <Fichier url={c.fichier} />{ROLES_SAISIE.includes(role) && c.statut !== "resiliee" && <Depot libelle="Scan de la convention signée" onFichier={deposer} />}
          </span>
        </Ligne>
        {!brouillon && c.statut !== "brouillon" && <div style={{ ...s.note, marginTop: "8px" }}>La convention est figée depuis sa soumission : une modification passe par un avenant.</div>}
      </Carte>
      <Carte titre="Clauses">
        {brouillon ? (
          <div style={{ display: "grid", gap: "8px" }}>
            <label style={{ fontSize: "13px" }}>Partir d'un modèle<br />
              <Choix valeur="" vide="Choisir un modèle…" libelle="Modèle de convention" options={(modeles.data || []).map((m) => [m.id, `${m.libelle} (${m.type_libelle})`])}
                onChange={(idModele) => { const m = (modeles.data || []).find((x) => String(x.id) === String(idModele)); if (m) setClauses(m.clauses); }} />
            </label>
            <textarea rows={14} value={clauses} onChange={(e) => setClauses(e.target.value)} aria-label="Clauses de la convention" style={{ ...s.champ, width: "100%" }} />
            <div><button type="button" style={s.btnSecondaire} disabled={clauses === c.clauses} onClick={() => maj({ clauses })}>Enregistrer les clauses</button></div>
          </div>
        ) : <div style={{ whiteSpace: "pre-wrap", fontSize: "14px" }}>{texte(c.clauses)}</div>}
      </Carte>
    </div>
  );
}

// ─── Obligations contractuelles ───────────────────────────────────────────────

const OBLIGATION = { type: "rapport_narratif", libelle: "", echeance: "" };

function Obligations({ c, role, envoyer }) {
  const [form, setForm] = useState(OBLIGATION);
  const peutSaisir = ROLES_SAISIE.includes(role) && c.statut !== "resiliee";
  const maj = (o, corps) => envoyer(api.patch(`partenariats/obligations/${o.id}/`, corps));
  const deposer = (o, f) => {
    const donnees = new FormData();
    donnees.append("fichier", f);
    maj(o, donnees);
  };
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("partenariats/obligations/", { ...form, convention: c.id })).then((ok) => ok && setForm(OBLIGATION));
  };
  return (
    <Carte titre="Obligations : rapports, audits, visibilité">
      <Tableau vide="Aucune obligation." colonnes={["Échéance", "Obligation", "Type", "Faite", "Le", "Rapport ou preuve", "Pièces de dépenses", "État", ""]}
        lignes={c.obligations.map((o) => [dateFr(o.echeance), o.libelle, o.type_libelle,
          <input key="f" type="checkbox" checked={o.faite} disabled={!peutSaisir} aria-label={`${o.libelle} faite`} onChange={(e) => maj(o, { faite: e.target.checked })} />,
          dateFr(o.date_faite),
          <span key="p" style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}><Fichier url={o.fichier} />{peutSaisir && <Depot libelle={`Rapport ou preuve de ${o.libelle}`} onFichier={(f) => deposer(o, f)} />}</span>,
          o.type !== "rapport_financier" ? "—" : o.pieces_verifiees ? `Vérifiées (${texte(o.verifie_par_nom)})`
            : o.faite && ROLES_FINANCES.includes(role) ? <button key="v" type="button" style={btnLigne} onClick={() => envoyer(api.post(`partenariats/obligations/${o.id}/verifier/`))}>Pièces vérifiées</button>
              : "À vérifier",
          o.alerte ? <Pastille key="a" niveau={o.alerte.niveau}>{o.alerte.niveau === "rouge" ? "En retard" : "Bientôt dû"}</Pastille> : o.faite ? <Pastille key="a" niveau="vert">Faite</Pastille> : "—",
          peutSaisir && !["signee", "resiliee"].includes(c.statut) ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`partenariats/obligations/${o.id}/`))}>Supprimer</button> : ""])} />
      {peutSaisir && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Type<br /><Choix valeur={form.type} libelle="Type d'obligation" options={Object.entries(TYPES_OBLIGATION)} onChange={(type) => setForm({ ...form, type })} /></label>
          <label>Obligation<br /><input required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "240px" }} /></label>
          <label>Échéance<br /><input type="date" required value={form.echeance} onChange={(e) => setForm({ ...form, echeance: e.target.value })} style={s.champ} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter</button>
        </form>
      )}
      <div style={{ ...s.note, marginTop: "8px" }}>Alerte 30 jours avant l'échéance, puis en retard. Les obligations de type « Visibilité » forment le plan de communication partenaires.</div>
    </Carte>
  );
}

// ─── Avenants ─────────────────────────────────────────────────────────────────

const AVENANT = { objet: "", date: "", date_fin: "", montant: "" };

function Avenants({ c, role, envoyer }) {
  const [form, setForm] = useState(AVENANT);
  const ouvert = role === "direction" && c.statut === "signee";
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("partenariats/avenants/", { ...form, convention: c.id, date_fin: form.date_fin || null, montant: form.montant === "" ? null : form.montant }))
      .then((ok) => ok && setForm(AVENANT));
  };
  return (
    <Carte titre="Avenants">
      <Tableau vide="Aucun avenant." colonnes={["N°", "Objet", "Date", "Nouvelle fin", "Nouveau montant (FCFA)", "Fichier"]}
        lignes={c.avenants.map((a) => [a.numero, a.objet, dateFr(a.date), dateFr(a.date_fin), a.montant === null ? "—" : fcfa(a.montant), <Fichier key="f" url={a.fichier} />])} />
      {ouvert ? (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Objet<br /><input required value={form.objet} onChange={(e) => setForm({ ...form, objet: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
          <label>Nouvelle fin<br /><input type="date" value={form.date_fin} onChange={(e) => setForm({ ...form, date_fin: e.target.value })} style={s.champ} /></label>
          <label>Nouveau montant (FCFA)<br /><input type="number" min="0" value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "140px" }} /></label>
          <button type="submit" style={s.btnSecondaire}>Enregistrer l'avenant</button>
        </form>
      ) : <p style={{ ...s.note, marginTop: "8px" }}>Les avenants portent sur une convention signée et sont enregistrés par la Direction.</p>}
    </Carte>
  );
}

// ─── Tranches de sous-subvention ──────────────────────────────────────────────

const TRANCHE = { montant: "", date_prevue: "", condition: "" };

function Tranches({ c, role, envoyer }) {
  const [form, setForm] = useState(TRANCHE);
  const peutSaisir = ROLES_SAISIE.includes(role) && c.statut !== "resiliee";
  const rapports = c.obligations.map((o) => [o.id, `${o.libelle} (${dateFr(o.echeance)})`]);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("partenariats/tranches/", { ...form, convention: c.id, condition: form.condition || null })).then((ok) => ok && setForm(TRANCHE));
  };
  return (
    <Carte titre="Tranches de la sous-subvention">
      <p style={{ fontSize: "14px", marginBottom: "10px" }}>{fcfa(c.total_tranches)} FCFA prévus en tranches sur {fcfa(c.montant)} FCFA.</p>
      <Tableau vide="Aucune tranche." colonnes={["N°", "Montant (FCFA)", "Prévue le", "Condition", "État", ""]}
        lignes={c.tranches.map((t) => [t.numero, fcfa(t.montant), dateFr(t.date_prevue), texte(t.condition_libelle),
          t.statut === "versee" ? <Pastille key="e" niveau="vert">Versée le {dateFr(t.date_versement)}</Pastille>
            : <Pastille key="e" niveau={t.bloquee ? "orange" : ""}>{t.condition_remplie ? "Versable" : "En attente du rapport"}</Pastille>,
          t.statut === "prevue" && (
            <span key="a" style={{ display: "inline-flex", gap: "6px" }}>
              {ROLES_FINANCES.includes(role) && c.statut === "signee" && t.condition_remplie && (
                <button type="button" style={btnLigne} onClick={() => envoyer(api.post(`partenariats/tranches/${t.id}/verser/`))}>Marquer versée</button>
              )}
              {peutSaisir && <button type="button" style={btnLigne} onClick={() => envoyer(api.delete(`partenariats/tranches/${t.id}/`))}>Supprimer</button>}
            </span>
          )])} />
      {peutSaisir && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Montant (FCFA)<br /><input type="number" min="1" required value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "140px" }} /></label>
          <label>Prévue le<br /><input type="date" required value={form.date_prevue} onChange={(e) => setForm({ ...form, date_prevue: e.target.value })} style={s.champ} /></label>
          <label>Conditionnée au rapport<br /><Choix valeur={form.condition} vide="Aucune condition" libelle="Rapport qui conditionne la tranche" options={rapports} onChange={(condition) => setForm({ ...form, condition })} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter</button>
        </form>
      )}
      <div style={{ ...s.note, marginTop: "8px" }}>
        Une tranche se verse quand son rapport est remis et, pour un rapport financier, que les Finances ont vérifié les pièces de dépenses. Le paiement lui-même passe par les décaissements.
      </div>
    </Carte>
  );
}
