import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Depot, Fichier } from "../consultants/ui";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { ACTIVES, AVIS, NIVEAU_STATUT, ROLES_CONSORTIUM, ROLES_LECTURE, ROLES_PARTENAIRE, ROLES_SAISIE, TYPES, TYPES_EVENEMENT } from "./outils";
import { Alertes } from "./ui";

const PARTIES = [
  { id: "fiche", libelle: "Fiche", Contenu: Fiche },
  { id: "grille", libelle: "Grille Go / No-Go", Contenu: Grille },
  { id: "retroplanning", libelle: "Rétroplanning", Contenu: Retroplanning },
  { id: "consortium", libelle: "Consortium", Contenu: Consortium },
  { id: "suivi", libelle: "Suivi", Contenu: Suivi },
];

// Fiche d'une opportunité (M30) : circuit Go / No-Go, grille, rétroplanning, consortium et suivi après soumission.
export default function Opportunite() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const ressource = useDonnees(`opportunites/opportunites/${id}/`);
  const choix = useDonnees("opportunites/choix/");
  const [partie, setPartie] = useState("fiche");
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const { Contenu } = PARTIES.find((p) => p.id === partie);
  return (
    <div>
      <Link to="/opportunites" style={s.lien}>← Appels et opportunités</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(o) => {
          const peutSaisir = ROLES_SAISIE.includes(role) && !["no_go", "abandonnee"].includes(o.statut);
          return (
            <div>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{o.reference} · {o.intitule}</h1>
                  <p style={s.sousTitre}>{o.type_libelle} · {o.bailleur_nom}{o.reference_appel ? ` · ${o.reference_appel}` : ""} · dépôt avant le {dateFr(o.date_limite)}</p>
                </div>
                <Alertes liste={o.alertes} />
              </div>
              <Circuit o={o} role={role} envoyer={envoyer} />
              <div style={{ margin: "1rem 0" }}>
                <Onglets onglets={PARTIES} actif={partie} onChange={setPartie} label="Parties de l'opportunité" />
              </div>
              <Contenu o={o} role={role} peutSaisir={peutSaisir} envoyer={envoyer} choix={choix.data || { bailleurs: [], programmes: [], sources: [], axes: [], comptes: [] }} />
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

// ─── Circuit Go / No-Go et résultat ───────────────────────────────────────────

function Circuit({ o, role, envoyer }) {
  const [commentaire, setCommentaire] = useState("");
  const [avis, setAvis] = useState({ avis: "go", commentaire: "" });
  const [resultat, setResultat] = useState({ montant_obtenu: "", debriefing: "", lecons: "" });
  const agir = (action, corps = {}) => envoyer(api.post(`opportunites/opportunites/${o.id}/${action}/`, corps)).then((ok) => ok && setCommentaire(""));
  const direction = role === "direction";
  const bouton = (libelle, action, corps = {}, primaire = false) => (
    <button key={action} type="button" style={primaire ? s.btnPrimaire : s.btnSecondaire} onClick={() => agir(action, corps)}>{libelle}</button>
  );
  const sansProposition = !o.proposition;
  return (
    <Carte titre="Décision et suivi">
      <div style={{ display: "flex", gap: "12px", alignItems: "center", flexWrap: "wrap", marginBottom: "10px" }}>
        <Pastille niveau={NIVEAU_STATUT[o.statut]}>{o.statut_libelle}</Pastille>
        <span style={s.note}>Veille (grille) → DE (Go / No-Go) → réponse dans la proposition M29 → résultat du bailleur</span>
      </div>
      {o.statut === "veille" && ROLES_SAISIE.includes(role) && (
        <div style={formLigne}>{bouton("Transmettre à la DE", "transmettre", {}, true)}
          <span style={s.note}>{o.score === null ? "Notez d'abord tous les critères de la grille." : `Score de la grille : ${o.score} %.`}</span>
        </div>
      )}
      {o.statut === "de" && direction && (
        <div style={formLigne}>
          <label>Motif ou commentaire<br /><input value={commentaire} onChange={(e) => setCommentaire(e.target.value)} style={{ ...s.champ, minWidth: "260px" }} /></label>
          {bouton("Go : préparer la réponse", "go", { commentaire }, true)}
          {bouton("No-Go", "no_go", { commentaire })}
          {bouton("Renvoyer en veille", "renvoyer", { commentaire })}
          <span style={s.note}>Score {o.score === null ? "—" : `${o.score} %`}, Go conseillé dès {o.seuil_go} %.</span>
        </div>
      )}
      {o.statut === "de" && !direction && <p style={s.note}>En attente de la décision de la DE.</p>}
      {o.date_decision && (
        <p style={{ ...s.note, marginTop: "8px" }}>{o.statut === "no_go" ? "No-Go" : "Go"} décidé par {texte(o.decide_par_nom)} le {dateFr(o.date_decision)}{o.motif_decision ? ` : ${o.motif_decision}` : ""}.</p>
      )}
      {o.proposition && (
        <div style={{ ...s.succes, marginTop: "10px" }}>Réponse préparée dans la proposition{" "}
          <Link to={`/propositions/${o.proposition}`} style={s.lien}>{o.proposition_reference}</Link> ({o.proposition_statut}) : la soumission et le résultat s'y enregistrent, l'opportunité suit.
        </div>
      )}
      {direction && sansProposition && (
        <div style={{ ...formLigne, marginTop: "10px" }}>
          {o.statut === "go" && bouton("Marquer soumise", "soumettre", {}, true)}
          {o.statut === "soumise" && (
            <>
              <label>Montant obtenu (FCFA)<br /><input type="number" min="1" value={resultat.montant_obtenu} onChange={(e) => setResultat({ ...resultat, montant_obtenu: e.target.value })} style={{ ...s.champ, width: "140px" }} /></label>
              {bouton("Retenue", "retenir", { montant_obtenu: resultat.montant_obtenu }, true)}
              <label>Débriefing du bailleur<br /><textarea rows={2} value={resultat.debriefing} onChange={(e) => setResultat({ ...resultat, debriefing: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
              <label>Leçons apprises<br /><textarea rows={2} value={resultat.lecons} onChange={(e) => setResultat({ ...resultat, lecons: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
              {bouton("Rejetée", "rejeter", { debriefing: resultat.debriefing, lecons: resultat.lecons })}
            </>
          )}
          {ACTIVES.includes(o.statut) && bouton("Abandonner", "abandonner")}
        </div>
      )}
      {o.statut === "retenue" && <div style={{ ...s.succes, marginTop: "10px" }}>Retenue : {fcfa(o.montant_obtenu)} FCFA obtenus.</div>}
      {o.statut === "rejetee" && <div style={{ ...s.avertissement, marginTop: "10px" }}><strong>Débriefing :</strong> {texte(o.debriefing)}<br /><strong>Leçons apprises :</strong> {texte(o.lecons)}</div>}
      {["veille", "de"].includes(o.statut) && ROLES_LECTURE.includes(role) && (
        <form style={{ ...formLigne, marginTop: "12px" }} onSubmit={(e) => {
          e.preventDefault();
          envoyer(api.post("opportunites/avis/", { ...avis, opportunite: o.id })).then((ok) => ok && setAvis({ avis: "go", commentaire: "" }));
        }}>
          <label>Mon avis<br /><Choix valeur={avis.avis} libelle="Mon avis" options={Object.entries(AVIS)} onChange={(a) => setAvis({ ...avis, avis: a })} /></label>
          <label>Commentaire<br /><input value={avis.commentaire} onChange={(e) => setAvis({ ...avis, commentaire: e.target.value })} style={{ ...s.champ, minWidth: "260px" }} /></label>
          <button type="submit" style={s.btnSecondaire}>Donner mon avis</button>
        </form>
      )}
      {o.avis.length > 0 && (
        <div style={{ marginTop: "12px" }}>
          <Tableau colonnes={["Date", "Par", "Avis", "Commentaire"]} lignes={o.avis.map((a) => [dateFr(a.date), texte(a.auteur_nom), a.avis_libelle, texte(a.commentaire)])} />
        </div>
      )}
    </Carte>
  );
}

// ─── Fiche ────────────────────────────────────────────────────────────────────

const CHAMPS = [
  ["intitule", "Objet", "text"], ["reference_appel", "Référence de l'appel", "text"], ["lots", "Lots", "text"],
  ["montant", "Montant ou plafond (FCFA)", "number"], ["cofinancement_exige", "Cofinancement exigé (%)", "number"],
  ["date_questions", "Date limite des questions", "date"], ["date_visite", "Visite ou réunion d'information", "date"], ["date_limite", "Date limite de dépôt", "date"],
  ["criteres_eligibilite", "Critères d'éligibilité", "text"], ["criteres_evaluation", "Critères d'évaluation", "text"],
  ["lien", "Lien vers l'appel", "text"], ["theme", "Thème", "text"], ["pays", "Pays", "text"],
  ["montant_sollicite", "Montant sollicité (FCFA)", "number"], ["probabilite", "Probabilité de succès (%)", "number"],
];

function Fiche({ o, peutSaisir, envoyer, choix }) {
  const maj = (corps) => envoyer(api.patch(`opportunites/opportunites/${o.id}/`, corps));
  const vide = { date: null, number: null, text: "" };
  const deposer = (f) => {
    const donnees = new FormData();
    donnees.append("fichier", f);
    envoyer(api.patch(`opportunites/opportunites/${o.id}/`, donnees));
  };
  const liste = (champ, libelle, options, videLibelle = "Aucun") => (
    <Ligne libelle={libelle}><Choix valeur={o[champ] ?? ""} vide={videLibelle} libelle={libelle} peutEcrire={peutSaisir} options={options} onChange={(v) => maj({ [champ]: v || null })} /></Ligne>
  );
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
      <Carte titre="L'appel">
        {CHAMPS.slice(0, 11).map(([champ, libelle, type]) => (
          <Ligne key={champ} libelle={libelle}>
            <Saisie key={`${champ}${o[champ]}`} type={type} valeur={o[champ]} largeur={type === "text" ? 260 : 150} peutEcrire={peutSaisir} libelle={libelle}
              afficher={type === "date" ? dateFr : champ === "montant" ? fcfa : undefined}
              onSauve={(v) => maj({ [champ]: v === "" ? (champ === "date_limite" ? o.date_limite : vide[type]) : v })} />
          </Ligne>
        ))}
        <Ligne libelle="Type"><Choix valeur={o.type} libelle="Type" peutEcrire={peutSaisir} options={Object.entries(TYPES)} onChange={(type) => maj({ type })} /></Ligne>
        <Ligne libelle="Dossier de l'appel">
          <span style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}><Fichier url={o.fichier} />{peutSaisir && <Depot libelle="Dossier de l'appel" onFichier={deposer} />}</span>
        </Ligne>
      </Carte>
      <Carte titre="Étiquettes et pilotage">
        {liste("bailleur", "Bailleur", choix.bailleurs.map((b) => [b.id, b.nom]), "Choisir…")}
        {liste("source", "Source", choix.sources.map((x) => [x.id, x.nom]), "Aucune")}
        {liste("axe", "Axe du plan stratégique", choix.axes.map((a) => [a.id, a.nom]))}
        {liste("programme", "Programme qui portera la réponse", choix.programmes.map((p) => [p.id, p.nom]))}
        {liste("responsable", "Responsable", choix.comptes.map((c) => [c.id, c.nom]), "Personne")}
        {CHAMPS.slice(11).map(([champ, libelle, type]) => (
          <Ligne key={champ} libelle={libelle}>
            <Saisie key={`${champ}${o[champ]}`} type={type} valeur={o[champ]} largeur={type === "text" ? 200 : 140} peutEcrire={peutSaisir} libelle={libelle}
              afficher={champ === "montant_sollicite" ? fcfa : undefined} onSauve={(v) => maj({ [champ]: v === "" ? (champ === "probabilite" ? 0 : vide[type]) : v })} />
          </Ligne>
        ))}
        <Ligne libelle="Montant retenu pour le pipeline">{o.sollicite ? `${fcfa(o.sollicite)} FCFA` : "—"}</Ligne>
        <div style={{ ...s.note, marginTop: "8px" }}>Le pipeline prend le montant demandé de la proposition liée dès qu'elle a un budget, à défaut le montant sollicité, à défaut le plafond.</div>
      </Carte>
    </div>
  );
}

// ─── Grille Go / No-Go ────────────────────────────────────────────────────────

const NOTES = [0, 1, 2, 3, 4, 5].map((n) => [String(n), String(n)]);

function Grille({ o, role, envoyer }) {
  const notable = o.statut === "veille" && ROLES_SAISIE.includes(role);
  const conseil = o.score === null ? null : o.score >= o.seuil_go;
  return (
    <Carte titre="Grille de notation pondérée">
      <Tableau colonnes={["Critère", "Poids", "Note (0 à 5)", "Points"]}
        lignes={o.notes.map((n) => [n.libelle, n.poids,
          <Choix key="n" valeur={n.note === null ? "" : String(n.note)} vide="—" libelle={`Note de ${n.libelle}`} peutEcrire={notable} options={NOTES}
            onChange={(v) => envoyer(api.patch(`opportunites/notes/${n.id}/`, { note: v === "" ? null : Number(v) }))} />,
          n.note === null ? "—" : `${n.note * n.poids} / ${5 * n.poids}`])} />
      <div style={{ display: "flex", gap: "12px", alignItems: "center", marginTop: "12px", flexWrap: "wrap" }}>
        <strong style={{ fontSize: "15px" }}>Score : {o.score === null ? "incomplet" : `${o.score} %`}</strong>
        {conseil !== null && <Pastille niveau={conseil ? "vert" : "orange"}>{conseil ? `Go conseillé (seuil ${o.seuil_go} %)` : `Sous le seuil de ${o.seuil_go} %`}</Pastille>}
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>
        {notable ? "La grille se note en veille, puis se fige à la transmission à la DE." : "Grille figée : elle ne se note qu'en veille, par la Direction ou un responsable."}
      </div>
    </Carte>
  );
}

// ─── Rétroplanning ────────────────────────────────────────────────────────────

function Retroplanning({ o, peutSaisir, envoyer, choix }) {
  const [form, setForm] = useState({ libelle: "", echeance: "", assignee: "" });
  const maj = (t, corps) => envoyer(api.patch(`opportunites/taches/${t.id}/`, corps));
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("opportunites/taches/", { ...form, opportunite: o.id, assignee: form.assignee || null })).then((ok) => ok && setForm({ libelle: "", echeance: "", assignee: "" }));
  };
  const faites = o.taches.filter((t) => t.faite).length;
  return (
    <Carte titre="Rétroplanning de la réponse">
      {o.taches.length === 0 && <p style={{ ...s.note, marginBottom: "10px" }}>Le rétroplanning se crée au Go, à partir de la date limite de dépôt (J-21 à J-1).</p>}
      {o.taches.length > 0 && <p style={{ fontSize: "14px", marginBottom: "10px" }}><strong>{faites}</strong> tâche(s) faite(s) sur {o.taches.length}. Alertes à J-15, J-7 et J-2 avant le dépôt.</p>}
      <Tableau vide="Aucune tâche." colonnes={["Faite", "Tâche", "Échéance", "Assignée à", ""]}
        lignes={o.taches.map((t) => [
          <input key="f" type="checkbox" checked={t.faite} disabled={!peutSaisir} aria-label={`${t.libelle} faite`} onChange={(e) => maj(t, { faite: e.target.checked })} />,
          t.libelle,
          <Saisie key={`e${t.id}${t.echeance}`} type="date" valeur={t.echeance} largeur={150} afficher={dateFr} peutEcrire={peutSaisir} libelle={`Échéance de ${t.libelle}`}
            onSauve={(v) => v && maj(t, { echeance: v })} />,
          <Choix key="a" valeur={t.assignee ?? ""} vide="Personne" libelle={`Assignée de ${t.libelle}`} peutEcrire={peutSaisir}
            options={choix.comptes.map((c) => [c.id, c.nom])} onChange={(v) => maj(t, { assignee: v || null })} />,
          peutSaisir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`opportunites/taches/${t.id}/`))}>Supprimer</button> : ""])} />
      {peutSaisir && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Nouvelle tâche<br /><input required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Échéance<br /><input type="date" required value={form.echeance} onChange={(e) => setForm({ ...form, echeance: e.target.value })} style={s.champ} /></label>
          <label>Assignée à<br /><Choix valeur={form.assignee} vide="Personne" libelle="Assignée à" options={choix.comptes.map((c) => [c.id, c.nom])} onChange={(assignee) => setForm({ ...form, assignee })} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter</button>
        </form>
      )}
    </Carte>
  );
}

// ─── Consortium ───────────────────────────────────────────────────────────────

const PARTENAIRE = { nom: "", role: "membre", taches: "", part_budget: "" };

function Consortium({ o, peutSaisir, envoyer }) {
  const [form, setForm] = useState(PARTENAIRE);
  const maj = (p, corps) => envoyer(api.patch(`opportunites/partenaires/${p.id}/`, corps));
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("opportunites/partenaires/", { ...form, opportunite: o.id, part_budget: form.part_budget || 0 })).then((ok) => ok && setForm(PARTENAIRE));
  };
  const total = o.partenaires.reduce((somme, p) => somme + p.part_budget, 0);
  return (
    <Carte titre="Consortium">
      <Ligne libelle="Rôle d'Impact'Lab">
        <Choix valeur={o.role} libelle="Rôle d'Impact'Lab" peutEcrire={peutSaisir} options={Object.entries(ROLES_CONSORTIUM)}
          onChange={(role) => envoyer(api.patch(`opportunites/opportunites/${o.id}/`, { role }))} />
      </Ligne>
      {o.role !== "seul" && (
        <div style={{ marginTop: "10px" }}>
          <Tableau vide="Aucun partenaire." colonnes={["Partenaire", "Rôle", "Tâches", "Part du budget (FCFA)", "Lettre d'engagement", ""]}
            lignes={o.partenaires.map((p) => [p.nom, p.role_libelle,
              <Saisie key={`t${p.id}${p.taches}`} type="text" valeur={p.taches} largeur={220} peutEcrire={peutSaisir} libelle={`Tâches de ${p.nom}`} onSauve={(v) => maj(p, { taches: v })} />,
              <Saisie key={`b${p.id}${p.part_budget}`} type="number" valeur={p.part_budget} largeur={130} afficher={fcfa} peutEcrire={peutSaisir} libelle={`Part de ${p.nom}`} onSauve={(v) => maj(p, { part_budget: v || 0 })} />,
              <input key="l" type="checkbox" checked={p.lettre_recue} disabled={!peutSaisir} aria-label={`Lettre d'engagement de ${p.nom} reçue`} onChange={(e) => maj(p, { lettre_recue: e.target.checked })} />,
              peutSaisir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`opportunites/partenaires/${p.id}/`))}>Retirer</button> : ""])} />
          <p style={{ ...s.note, marginTop: "8px" }}>Parts des partenaires : {fcfa(total)} FCFA. L'accord de consortium se prépare et se signe dans <Link to="/partenariats?onglet=conventions" style={s.lien}>Partenariats et conventions</Link>.</p>
          {peutSaisir && (
            <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
              <label>Partenaire<br /><input required value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} style={s.champ} /></label>
              <label>Rôle<br /><Choix valeur={form.role} libelle="Rôle du partenaire" options={Object.entries(ROLES_PARTENAIRE)} onChange={(role) => setForm({ ...form, role })} /></label>
              <label>Tâches<br /><input value={form.taches} onChange={(e) => setForm({ ...form, taches: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
              <label>Part du budget (FCFA)<br /><input type="number" min="0" value={form.part_budget} onChange={(e) => setForm({ ...form, part_budget: e.target.value })} style={{ ...s.champ, width: "130px" }} /></label>
              <button type="submit" style={s.btnSecondaire}>Ajouter</button>
            </form>
          )}
        </div>
      )}
    </Carte>
  );
}

// ─── Suivi après soumission ───────────────────────────────────────────────────

function Suivi({ o, peutSaisir, envoyer }) {
  const [form, setForm] = useState({ type: "accuse", date: "", description: "" });
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("opportunites/evenements/", { ...form, opportunite: o.id })).then((ok) => ok && setForm({ type: "accuse", date: "", description: "" }));
  };
  const maj = (corps) => envoyer(api.patch(`opportunites/opportunites/${o.id}/`, corps));
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
      <Carte titre="Journal après soumission">
        {o.date_soumission && <p style={{ fontSize: "14px", marginBottom: "10px" }}>Soumise le {dateFr(o.date_soumission)}.</p>}
        <Tableau vide="Aucun échange enregistré." colonnes={["Date", "Échange", "Description", "Par", ""]}
          lignes={o.evenements.map((ev) => [dateFr(ev.date), ev.type_libelle, texte(ev.description), texte(ev.auteur_nom),
            peutSaisir ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`opportunites/evenements/${ev.id}/`))}>Supprimer</button> : ""])} />
        {peutSaisir && (
          <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
            <label>Échange<br /><Choix valeur={form.type} libelle="Type d'échange" options={Object.entries(TYPES_EVENEMENT)} onChange={(type) => setForm({ ...form, type })} /></label>
            <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
            <label>Description<br /><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <button type="submit" style={s.btnSecondaire}>Ajouter</button>
          </form>
        )}
      </Carte>
      <Carte titre="Débriefing et leçons apprises">
        <Ligne libelle="Débriefing du bailleur">
          <Saisie key={`d${o.debriefing}`} type="text" valeur={o.debriefing} largeur={260} peutEcrire={peutSaisir} libelle="Débriefing du bailleur" onSauve={(v) => maj({ debriefing: v })} />
        </Ligne>
        <Ligne libelle="Leçons apprises">
          <Saisie key={`l${o.lecons}`} type="text" valeur={o.lecons} largeur={260} peutEcrire={peutSaisir} libelle="Leçons apprises" onSauve={(v) => maj({ lecons: v })} />
        </Ligne>
        <div style={{ ...s.note, marginTop: "8px" }}>Les leçons alimentent les prochaines décisions Go / No-Go sur ce bailleur et ce thème.</div>
      </Carte>
    </div>
  );
}
