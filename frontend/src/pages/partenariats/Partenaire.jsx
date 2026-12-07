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
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { CATEGORIES, ETAPES, NIVEAU_RESULTAT, NIVEAU_STATUT, RESULTATS, RISQUES, ROLES_SAISIE, SANTE, TYPES_INTERACTION } from "./outils";

const PARTIES = [
  { id: "fiche", libelle: "Fiche", Contenu: Fiche },
  { id: "diligence", libelle: "Diligence", Contenu: Diligence },
  { id: "capacites", libelle: "Capacités", Contenu: Capacites },
  { id: "echanges", libelle: "Échanges", Contenu: Echanges },
  { id: "evaluations", libelle: "Évaluations", Contenu: Evaluations },
  { id: "vue360", libelle: "Vue 360°", Contenu: Vue360 },
];
const CYCLE = Object.keys(ETAPES).filter((e) => e !== "cloture");

// Fiche d'un partenaire (M31) : cycle de vie, diligence, capacités, échanges, évaluation annuelle et vue à 360°.
export default function Partenaire() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const ressource = useDonnees(`partenariats/partenaires/${id}/`);
  const choix = useDonnees("partenariats/choix/");
  const [partie, setPartie] = useState("fiche");
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const { Contenu } = PARTIES.find((p) => p.id === partie);
  return (
    <div>
      <Link to="/partenariats" style={s.lien}>← Partenariats et conventions</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(p) => {
          const peutSaisir = ROLES_SAISIE.includes(role) && p.etape !== "cloture";
          return (
            <div>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{p.nom}{p.sigle ? ` (${p.sigle})` : ""}</h1>
                  <p style={s.sousTitre}>Partenaire {p.categorie_libelle.toLowerCase()}{p.pays ? ` · ${p.pays}` : ""}{p.bailleur_nom ? ` · fiche bailleur : ${p.bailleur_nom}` : ""}</p>
                </div>
                <Alertes liste={p.alertes} />
              </div>
              <Cycle p={p} role={role} envoyer={envoyer} />
              <div style={{ margin: "1rem 0" }}>
                <Onglets onglets={PARTIES} actif={partie} onChange={setPartie} label="Parties de la fiche partenaire" />
              </div>
              <Contenu p={p} role={role} peutSaisir={peutSaisir} envoyer={envoyer} choix={choix.data || { bailleurs: [], comptes: [] }} />
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

// ─── Cycle de vie ─────────────────────────────────────────────────────────────

function Cycle({ p, role, envoyer }) {
  const [motif, setMotif] = useState("");
  const rang = CYCLE.indexOf(p.etape);
  const agir = (action, corps = {}) => envoyer(api.post(`partenariats/partenaires/${p.id}/${action}/`, corps)).then((ok) => ok && setMotif(""));
  return (
    <Carte titre="Cycle de vie du partenariat">
      <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "10px" }}>
        {CYCLE.map((e, i) => (
          <Pastille key={e} niveau={p.etape === "cloture" ? "" : i < rang ? "vert" : i === rang ? "orange" : ""}>{i + 1}. {ETAPES[e]}</Pastille>
        ))}
        {p.etape === "cloture" && <Pastille niveau="rouge">Clôturé</Pastille>}
      </div>
      {p.etape === "cloture" && <p style={s.note}>Motif de clôture : {texte(p.motif_cloture)}</p>}
      {p.etape !== "cloture" && ROLES_SAISIE.includes(role) && (
        <div style={formLigne}>
          {!p.refus_avancer && <button type="button" style={s.btnPrimaire} onClick={() => agir("avancer")}>Passer à : {ETAPES[CYCLE[rang + 1]]}</button>}
          {p.refus_avancer && <span style={s.note}>{p.refus_avancer}</span>}
          {role === "direction" && (
            <>
              <label>Motif de clôture<br /><input value={motif} onChange={(e) => setMotif(e.target.value)} style={{ ...s.champ, minWidth: "220px" }} /></label>
              <button type="button" style={s.btnSecondaire} onClick={() => agir("clore", { motif })}>Clore le partenariat</button>
            </>
          )}
        </div>
      )}
    </Carte>
  );
}

// ─── Fiche ────────────────────────────────────────────────────────────────────

const CHAMPS = [
  ["nom", "Nom", "text"], ["sigle", "Sigle", "text"], ["pays", "Pays", "text"], ["adresse", "Adresse", "text"], ["site", "Site web", "url"],
  ["email", "Courriel", "email"], ["telephone", "Téléphone", "text"], ["entites", "Entités d'Impact'Lab concernées", "text"],
  ["interet_strategique", "Intérêt stratégique", "text"],
];
const NOTES = [1, 2, 3, 4, 5].map((n) => [String(n), String(n)]);
const CONTACT = { nom: "", fonction: "", email: "", telephone: "" };

function Fiche({ p, peutSaisir, envoyer, choix }) {
  const [contact, setContact] = useState(CONTACT);
  const maj = (corps) => envoyer(api.patch(`partenariats/partenaires/${p.id}/`, corps));
  const bailleurs = choix.bailleurs.filter((b) => !b.partenaire || b.partenaire === p.id);
  const note = (champ, libelle) => (
    <Ligne libelle={libelle}>
      <Choix valeur={p[champ] === null ? "" : String(p[champ])} vide="—" libelle={libelle} peutEcrire={peutSaisir} options={NOTES} onChange={(v) => maj({ [champ]: v ? Number(v) : null })} />
    </Ligne>
  );
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
      <Carte titre="Identité">
        {CHAMPS.map(([champ, libelle, type]) => (
          <Ligne key={champ} libelle={libelle}>
            <Saisie key={`${champ}${p[champ]}`} type={type} valeur={p[champ]} largeur={240} peutEcrire={peutSaisir} libelle={libelle}
              onSauve={(v) => (champ !== "nom" || v) && maj({ [champ]: v })} />
          </Ligne>
        ))}
        <Ligne libelle="Catégorie"><Choix valeur={p.categorie} libelle="Catégorie" peutEcrire={peutSaisir} options={Object.entries(CATEGORIES)} onChange={(categorie) => maj({ categorie })} /></Ligne>
      </Carte>
      <Carte titre="Pilotage de la relation">
        <Ligne libelle="Fiche bailleur liée">
          <Choix valeur={p.bailleur ?? ""} vide="Aucune" libelle="Fiche bailleur liée" peutEcrire={peutSaisir} options={bailleurs.map((b) => [b.id, b.nom])} onChange={(v) => maj({ bailleur: v || null })} />
        </Ligne>
        <Ligne libelle="Responsable du suivi">
          <Choix valeur={p.responsable ?? ""} vide="Personne" libelle="Responsable du suivi" peutEcrire={peutSaisir} options={choix.comptes.map((c) => [c.id, c.nom])} onChange={(v) => maj({ responsable: v || null })} />
        </Ligne>
        {note("influence", "Influence (1 à 5)")}
        {note("interet", "Intérêt pour Impact'Lab (1 à 5)")}
        <Ligne libelle="Cartographie">{texte(p.quadrant)}</Ligne>
        <div style={{ ...s.note, marginTop: "8px" }}>« Haut » = 4 ou 5. Les deux notes placent le partenaire dans la cartographie de l'onglet Partenaires.</div>
      </Carte>
      <Carte titre="Contacts" style={{ gridColumn: "1 / -1" }}>
        <Tableau vide="Aucun contact." colonnes={["Nom", "Fonction", "Courriel", "Téléphone", "Principal", ""]}
          lignes={p.contacts.map((c) => [c.nom, texte(c.fonction), texte(c.email), texte(c.telephone),
            <input key="p" type="checkbox" checked={c.principal} disabled={!peutSaisir} aria-label={`${c.nom} contact principal`}
              onChange={(e) => envoyer(api.patch(`partenariats/contacts/${c.id}/`, { principal: e.target.checked }))} />,
            peutSaisir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`partenariats/contacts/${c.id}/`))}>Retirer</button> : ""])} />
        {peutSaisir && (
          <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => {
            e.preventDefault();
            envoyer(api.post("partenariats/contacts/", { ...contact, partenaire: p.id })).then((ok) => ok && setContact(CONTACT));
          }}>
            {Object.entries({ nom: "Nom", fonction: "Fonction", email: "Courriel", telephone: "Téléphone" }).map(([champ, libelle]) => (
              <label key={champ}>{libelle}<br /><input required={champ === "nom"} type={champ === "email" ? "email" : "text"} value={contact[champ]}
                onChange={(e) => setContact({ ...contact, [champ]: e.target.value })} style={s.champ} /></label>
            ))}
            <button type="submit" style={s.btnSecondaire}>Ajouter</button>
          </form>
        )}
      </Carte>
    </div>
  );
}

// ─── Diligence raisonnable ────────────────────────────────────────────────────

function Diligence({ p, peutSaisir, envoyer }) {
  const maj = (v, corps) => envoyer(api.patch(`partenariats/verifications/${v.id}/`, corps));
  const deposer = (v, f) => {
    const donnees = new FormData();
    donnees.append("fichier", f);
    maj(v, donnees);
  };
  return (
    <Carte titre="Diligence raisonnable">
      <Tableau colonnes={["Vérification", "Résultat", "Commentaire", "Pièce", "Faite le", "Par"]}
        lignes={p.verifications.map((v) => [v.libelle,
          peutSaisir
            ? <Choix key="r" valeur={v.resultat} vide="En attente" libelle={`Résultat de ${v.libelle}`} options={Object.entries(RESULTATS)} onChange={(resultat) => maj(v, { resultat })} />
            : <Pastille key="r" niveau={NIVEAU_RESULTAT[v.resultat] || ""}>{v.resultat_libelle || "En attente"}</Pastille>,
          <Saisie key={`c${v.id}${v.commentaire}`} type="text" valeur={v.commentaire} largeur={220} peutEcrire={peutSaisir} libelle={`Commentaire sur ${v.libelle}`} onSauve={(commentaire) => maj(v, { commentaire })} />,
          <span key="f" style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}><Fichier url={v.fichier} />{peutSaisir && <Depot libelle={`Pièce de ${v.libelle}`} onFichier={(f) => deposer(v, f)} />}</span>,
          dateFr(v.date), texte(v.auteur_nom)])} />
      <div style={{ ...s.note, marginTop: "8px" }}>
        Le criblage contre les listes de sanctions (ONU, UE, OFAC) se fait à la main et se consigne ici. Une vérification non conforme bloque le partenariat ; une réserve reste signalée en alerte.
      </div>
    </Carte>
  );
}

// ─── Capacités ────────────────────────────────────────────────────────────────

const NOTES_CAPACITE = [["1", "1 — faible"], ["2", "2 — à renforcer"], ["3", "3 — satisfaisant"], ["4", "4 — fort"]];

function Capacites({ p, peutSaisir, envoyer }) {
  const maj = (c, corps) => envoyer(api.patch(`partenariats/capacites/${c.id}/`, corps));
  const risque = p.niveau_risque && RISQUES[p.niveau_risque];
  return (
    <Carte titre="Grille d'évaluation organisationnelle">
      <Tableau colonnes={["Domaine", "Note (1 à 4)", "Commentaire"]}
        lignes={p.capacites.map((c) => [c.domaine,
          <Choix key="n" valeur={c.note === null ? "" : String(c.note)} vide="—" libelle={`Note de ${c.domaine}`} peutEcrire={peutSaisir} options={NOTES_CAPACITE}
            onChange={(v) => maj(c, { note: v ? Number(v) : null })} />,
          <Saisie key={`c${c.id}${c.commentaire}`} type="text" valeur={c.commentaire} largeur={280} peutEcrire={peutSaisir} libelle={`Commentaire sur ${c.domaine}`} onSauve={(commentaire) => maj(c, { commentaire })} />])} />
      <div style={{ display: "flex", gap: "12px", alignItems: "center", marginTop: "12px" }}>
        <strong style={{ fontSize: "15px" }}>Niveau de risque :</strong>
        {risque ? <Pastille niveau={risque[1]}>{risque[0]}</Pastille> : <span style={s.note}>grille incomplète</span>}
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>Moyenne d'au moins 3 : risque faible ; d'au moins 2 : modéré ; en dessous : élevé.</div>
    </Carte>
  );
}

// ─── Échanges, réunions et engagements ────────────────────────────────────────

const INTERACTION = { type: "echange", date: "", objet: "", compte_rendu: "", suite: "", echeance: "" };

function Echanges({ p, peutSaisir, envoyer }) {
  const [form, setForm] = useState(INTERACTION);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("partenariats/interactions/", { ...form, partenaire: p.id, echeance: form.echeance || null })).then((ok) => ok && setForm(INTERACTION));
  };
  return (
    <Carte titre="Historique des échanges">
      <Tableau vide="Aucun échange enregistré." colonnes={["Date", "Type", "Objet", "Compte rendu", "Suite à donner", "Échéance", "Faite", "Par", ""]}
        lignes={p.interactions.map((i) => [dateFr(i.date), i.type_libelle, i.objet, texte(i.compte_rendu), texte(i.suite), dateFr(i.echeance),
          i.suite ? <input key="f" type="checkbox" checked={i.faite} disabled={!peutSaisir} aria-label={`Suite de ${i.objet} faite`}
            onChange={(e) => envoyer(api.patch(`partenariats/interactions/${i.id}/`, { faite: e.target.checked }))} /> : "—",
          texte(i.auteur_nom),
          peutSaisir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`partenariats/interactions/${i.id}/`))}>Supprimer</button> : ""])} />
      {peutSaisir && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Type<br /><Choix valeur={form.type} libelle="Type d'échange" options={Object.entries(TYPES_INTERACTION)} onChange={(type) => setForm({ ...form, type })} /></label>
          <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
          <label>Objet<br /><input required value={form.objet} onChange={(e) => setForm({ ...form, objet: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
          <label>Compte rendu<br /><input value={form.compte_rendu} onChange={(e) => setForm({ ...form, compte_rendu: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Suite à donner<br /><input value={form.suite} onChange={(e) => setForm({ ...form, suite: e.target.value })} style={s.champ} /></label>
          <label>Échéance<br /><input type="date" value={form.echeance} onChange={(e) => setForm({ ...form, echeance: e.target.value })} style={s.champ} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter</button>
        </form>
      )}
    </Carte>
  );
}

// ─── Évaluation annuelle et score de santé ────────────────────────────────────

const EVALUATION = { date: "", valeur_ajoutee: "4", relation: "4", avis_partenaire: "4", commentaire: "", decision: "renouveler" };

function Evaluations({ p, role, envoyer }) {
  const [form, setForm] = useState(EVALUATION);
  const ouverte = ROLES_SAISIE.includes(role) && ["mise_en_oeuvre", "evaluation"].includes(p.etape);
  const ajouter = (e) => {
    e.preventDefault();
    const annee = Number((form.date || "").slice(0, 4)) || new Date().getFullYear();
    envoyer(api.post("partenariats/evaluations/", { ...form, partenaire: p.id, annee })).then((ok) => ok && setForm(EVALUATION));
  };
  const note = (champ, libelle) => (
    <label>{libelle}<br /><Choix valeur={form[champ]} libelle={libelle} options={NOTES} onChange={(v) => setForm({ ...form, [champ]: v })} /></label>
  );
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Score de santé du partenariat">
        {p.sante ? (
          <div style={grilleChiffres}>
            <Chiffre libelle="Score de santé" note={`dernière évaluation : ${p.sante.evaluation}`}><Pastille niveau={SANTE[p.sante.niveau]}>{p.sante.score} / 100</Pastille></Chiffre>
            <Chiffre libelle="Obligations échues tenues">{p.sante.obligations_tenues === null ? "—" : `${p.sante.obligations_tenues} %`}</Chiffre>
          </div>
        ) : <p style={s.note}>Aucune évaluation : pas encore de score.</p>}
        <div style={{ ...s.note, marginTop: "8px" }}>Moyenne des obligations échues tenues et des trois notes de la dernière évaluation (note × 20). 75 et plus : bon ; 50 et plus : à surveiller.</div>
      </Carte>
      <Carte titre="Évaluations annuelles croisées">
        <Tableau vide="Aucune évaluation." colonnes={["Année", "Date", "Valeur ajoutée", "Relation", "Avis du partenaire", "Décision", "Commentaire", "Par"]}
          lignes={p.evaluations.map((e) => [e.annee, dateFr(e.date), `${e.valeur_ajoutee} / 5`, `${e.relation} / 5`, `${e.avis_partenaire} / 5`,
            e.decision_libelle, texte(e.commentaire), texte(e.auteur_nom)])} />
        {ouverte ? (
          <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
            <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
            {note("valeur_ajoutee", "Valeur ajoutée")}
            {note("relation", "Qualité de la relation")}
            {note("avis_partenaire", "Avis du partenaire sur Impact'Lab")}
            <label>Décision<br /><Choix valeur={form.decision} libelle="Décision" options={[["renouveler", "Renouveler"], ["clore", "Clore"]]} onChange={(decision) => setForm({ ...form, decision })} /></label>
            <label>Commentaire{form.decision === "clore" ? " (obligatoire)" : ""}<br /><input value={form.commentaire} onChange={(e) => setForm({ ...form, commentaire: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <button type="submit" style={s.btnSecondaire}>Enregistrer l'évaluation</button>
          </form>
        ) : <p style={{ ...s.note, marginTop: "8px" }}>L'évaluation annuelle s'ouvre pendant la mise en œuvre du partenariat.</p>}
      </Carte>
    </div>
  );
}

// ─── Vue à 360° ───────────────────────────────────────────────────────────────

function Vue360({ p }) {
  const ressource = useDonnees(`partenariats/partenaires/${p.id}/vue360/`);
  return (
    <Etat ressource={ressource}>
      {(v) => (
        <div style={{ display: "grid", gap: "1rem" }}>
          <div style={grilleChiffres}>
            <Chiffre libelle="Conventions signées">{fcfa(v.montant_conventions)} FCFA</Chiffre>
            <Chiffre libelle="Obligations à rendre">{v.obligations.length}</Chiffre>
            {v.bailleur && <Chiffre libelle="Financements prévus" note={`dont ${fcfa(v.bailleur.total_realise)} FCFA reçus`}>{fcfa(v.bailleur.total_prevu)} FCFA</Chiffre>}
          </div>
          <Carte titre="Conventions">
            <Tableau vide="Aucune convention." colonnes={["Référence", "Type", "Objet", "Montant (FCFA)", "Fin", "Statut"]}
              lignes={v.conventions.map((c) => [<Link key="r" to={`/partenariats/conventions/${c.id}`} style={s.lien}>{c.reference}</Link>, c.type, c.objet, fcfa(c.montant), dateFr(c.date_fin), c.statut])} />
          </Carte>
          <Carte titre="Rapports et obligations dus">
            <Tableau vide="Rien à rendre." colonnes={["Échéance", "Convention", "Obligation", "Type", "État"]}
              lignes={v.obligations.map((o) => [dateFr(o.echeance), o.convention, o.libelle, o.type,
                o.alerte ? <Pastille key="a" niveau={o.alerte.niveau}>{o.alerte.niveau === "rouge" ? "En retard" : "Bientôt dû"}</Pastille> : "À venir"])} />
          </Carte>
          {v.bailleur ? (
            <>
              <Carte titre={`Financements de ${v.bailleur.nom}`}>
                <Tableau vide="Aucun financement." colonnes={["Programme", "Projet", "Convention", "Prévu (FCFA)", "Reçu (FCFA)", "Statut"]}
                  lignes={v.bailleur.financements.map((f) => [f.programme, texte(f.projet), texte(f.convention), fcfa(f.prevu), fcfa(f.realise), f.statut])} />
              </Carte>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem" }}>
                <Carte titre="Propositions (M29)">
                  <Tableau vide="Aucune proposition." colonnes={["Référence", "Intitulé", "Statut"]}
                    lignes={v.bailleur.propositions.map((x) => [<Link key="r" to={`/propositions/${x.id}`} style={s.lien}>{x.reference}</Link>, x.intitule, x.statut])} />
                </Carte>
                <Carte titre="Opportunités (M30)">
                  <Tableau vide="Aucune opportunité." colonnes={["Référence", "Objet", "Statut"]}
                    lignes={v.bailleur.opportunites.map((x) => [<Link key="r" to={`/opportunites/${x.id}`} style={s.lien}>{x.reference}</Link>, x.intitule, x.statut])} />
                </Carte>
                <Carte titre="Risques (M28)">
                  <Tableau vide="Aucun risque enregistré." colonnes={["Référence", "Risque", "Statut"]}
                    lignes={v.bailleur.risques.map((x) => [x.reference, x.intitule, x.statut])} />
                </Carte>
              </div>
            </>
          ) : <p style={s.note}>Reliez une fiche bailleur (onglet Fiche) pour voir ici les financements, propositions, opportunités et risques.</p>}
          <Carte titre="Derniers échanges">
            <Tableau vide="Aucun échange." colonnes={["Date", "Type", "Objet"]} lignes={v.interactions.map((i) => [dateFr(i.date), i.type, i.objet])} />
          </Carte>
          <p style={s.note}>Conventions de la fiche : {p.conventions.filter((c) => c.statut === "signee").length} signée(s) sur {p.conventions.length}.
            {" "}{p.conventions.filter((c) => NIVEAU_STATUT[c.statut] === "orange").length} dans le circuit.</p>
        </div>
      )}
    </Etat>
  );
}
