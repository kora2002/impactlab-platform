import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, exporterCsv, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { CATEGORIES_BUDGET, DEVISES, NIVEAU_STATUT, ROLES_ETAPE, ROLES_REDACTION, ROLES_VALIDATION, TYPES, UNITES, compter } from "./outils";

const PARTIES = [
  { id: "sections", libelle: "Sections", Contenu: Sections },
  { id: "budget", libelle: "Budget", Contenu: Budget },
  { id: "conformite", libelle: "Conformité", Contenu: Conformite },
  { id: "informations", libelle: "Informations", Contenu: Informations },
];
const devise = (montant, p) => `${Number(montant).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${p.devise}`;

// Fiche d'une proposition (M29) : circuit de validation, sections, budget, conformité et décision.
export default function Proposition() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const ressource = useDonnees(`propositions/propositions/${id}/`);
  const [partie, setPartie] = useState("sections");
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const { Contenu } = PARTIES.find((p) => p.id === partie);
  return (
    <div>
      <Link to="/propositions" style={s.lien}>← Propositions</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(p) => {
          const enRedaction = p.statut === "redaction";
          const droits = { role, enRedaction, peutRediger: enRedaction && ROLES_REDACTION.includes(role), peutValiderSection: enRedaction && ROLES_VALIDATION.includes(role) };
          return (
            <div>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{p.reference} · {p.intitule}</h1>
                  <p style={s.sousTitre}>{p.type_libelle} · {p.bailleur_nom} · programme {p.programme_nom}{p.date_limite ? ` · dépôt avant le ${dateFr(p.date_limite)}` : ""}</p>
                </div>
                <Link to={`/propositions/${p.id}/imprimer`} style={s.btnSecondaire}>Imprimer ou exporter</Link>
              </div>
              <Circuit p={p} role={role} envoyer={envoyer} />
              <div style={{ margin: "1rem 0" }}>
                <Onglets onglets={PARTIES} actif={partie} onChange={setPartie} label="Parties de la proposition" />
              </div>
              <Contenu p={p} droits={droits} envoyer={envoyer} />
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

// ─── Circuit et décision ──────────────────────────────────────────────────────

function Circuit({ p, role, envoyer }) {
  const [commentaire, setCommentaire] = useState("");
  const [rejet, setRejet] = useState({ motifs_rejet: "", lecons: "" });
  const agir = (action, corps = {}) => envoyer(api.post(`propositions/propositions/${p.id}/${action}/`, corps)).then((ok) => ok && setCommentaire(""));
  const direction = role === "direction";
  const avis = ROLES_ETAPE[p.statut]?.includes(role);
  const bouton = (libelle, action, corps, primaire = false) => (
    <button key={action} type="button" style={primaire ? s.btnPrimaire : s.btnSecondaire} onClick={() => agir(action, corps)}>{libelle}</button>
  );
  const actions = [];
  if (p.statut === "redaction" && ROLES_REDACTION.includes(role)) actions.push(bouton("Transmettre au Responsable Programmes", "transmettre", {}, true));
  if (avis && p.statut !== "de") actions.push(bouton(p.statut === "programmes" ? "Approuver, transmettre au RAF" : "Approuver le budget, transmettre à la DE", "approuver", { commentaire }, true));
  if (avis && p.statut === "de") actions.push(bouton("Valider et signer", "valider", { commentaire }, true));
  if (avis) actions.push(bouton("Renvoyer en rédaction", "renvoyer", { commentaire }));
  if (direction && p.statut === "validee") actions.push(bouton("Marquer soumise au bailleur", "soumettre", {}, true));
  if (direction && ["redaction", "programmes", "raf", "de", "validee"].includes(p.statut)) actions.push(bouton("Abandonner", "abandonner", { commentaire }));
  return (
    <Carte titre="Circuit de validation">
      <div style={{ display: "flex", gap: "12px", alignItems: "center", flexWrap: "wrap", marginBottom: "10px" }}>
        <Pastille niveau={NIVEAU_STATUT[p.statut]}>{p.statut_libelle}</Pastille>
        <span style={s.note}>Rédaction → Responsable Programmes → RAF (budget) → DE (validation et signature) → soumission au bailleur</span>
      </div>
      {actions.length > 0 && (
        <div style={formLigne}>
          {(avis || direction) && <label>Commentaire<br /><input value={commentaire} onChange={(e) => setCommentaire(e.target.value)} style={{ ...s.champ, minWidth: "260px" }} /></label>}
          {actions}
        </div>
      )}
      {direction && p.statut === "soumise" && (
        <div style={{ ...formLigne, marginTop: "10px" }}>
          {bouton("Retenue : créer le projet", "retenir", {}, true)}
          <label>Motifs du rejet<br /><textarea rows={2} value={rejet.motifs_rejet} onChange={(e) => setRejet({ ...rejet, motifs_rejet: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Leçons apprises<br /><textarea rows={2} value={rejet.lecons} onChange={(e) => setRejet({ ...rejet, lecons: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          {bouton("Rejetée", "rejeter", rejet)}
        </div>
      )}
      {p.statut === "retenue" && p.projet && <div style={{ ...s.succes, marginTop: "10px" }}>Projet créé : <Link to={`/projets/${p.projet}`} style={s.lien}>{p.projet_code}</Link>, avec sa convention, ses lignes budgétaires et ses activités.</div>}
      {p.statut === "rejetee" && <div style={{ ...s.avertissement, marginTop: "10px" }}><strong>Motifs :</strong> {p.motifs_rejet}<br /><strong>Leçons apprises :</strong> {p.lecons}</div>}
      {p.date_soumission && <p style={{ ...s.note, marginTop: "8px" }}>Soumise au bailleur le {dateFr(p.date_soumission)}. Cette version n'est plus modifiable.</p>}
      {p.avis.length > 0 && (
        <div style={{ marginTop: "12px" }}>
          <Tableau colonnes={["Date", "Étape", "Avis", "Par", "Commentaire"]}
            lignes={p.avis.map((a) => [dateFr(a.date), a.etape_libelle, a.decision_libelle, texte(a.auteur_nom), texte(a.commentaire)])} />
        </div>
      )}
    </Carte>
  );
}

// ─── Sections ─────────────────────────────────────────────────────────────────

function Sections({ p, droits, envoyer }) {
  const choix = useDonnees("propositions/choix/");
  const contenus = useDonnees("propositions/contenus/");
  const valides = p.sections.filter((x) => x.date_validation).length;
  return (
    <div>
      <p style={{ fontSize: "14px", marginBottom: "10px" }}><strong>{valides}</strong> section(s) validée(s) sur {p.sections.length}. Une section validée est verrouillée.</p>
      {p.sections.map((sec) => (
        <Section key={`${sec.id}-${sec.date_validation}`} sec={sec} droits={droits} envoyer={envoyer}
          contributeurs={choix.data?.contributeurs || []} contenus={contenus.data || []} />
      ))}
    </div>
  );
}

function Section({ sec, droits, envoyer, contributeurs, contenus }) {
  const [valeur, setValeur] = useState(sec.texte);
  const modifiable = droits.peutRediger && !sec.date_validation;
  const n = compter(valeur, sec.unite);
  const depasse = sec.limite && n > sec.limite;
  const maj = (corps) => envoyer(api.patch(`propositions/sections/${sec.id}/`, corps));
  const inserer = (id) => {
    const contenu = contenus.find((c) => String(c.id) === String(id));
    if (!contenu) return;
    const texteComplet = valeur ? `${valeur}\n\n${contenu.texte}` : contenu.texte;
    setValeur(texteComplet);
    maj({ texte: texteComplet });
  };
  return (
    <Carte titre={`${sec.ordre}. ${sec.titre}`} style={{ marginBottom: "1rem" }}>
      {sec.consigne && <p style={{ ...s.note, marginBottom: "8px" }}>{sec.consigne}</p>}
      {modifiable
        ? <textarea value={valeur} onChange={(e) => setValeur(e.target.value)} onBlur={() => valeur !== sec.texte && maj({ texte: valeur })} rows={6}
            aria-label={`Texte de la section ${sec.titre}`} style={{ ...s.champ, width: "100%", boxSizing: "border-box", fontFamily: "inherit", lineHeight: 1.5 }} />
        : <div style={{ whiteSpace: "pre-wrap", fontSize: "14px", lineHeight: 1.6 }}>{sec.texte || <span style={s.note}>Pas encore rédigée.</span>}</div>}
      <div style={{ display: "flex", gap: "14px", alignItems: "end", flexWrap: "wrap", marginTop: "8px", fontSize: "13px", color: "#71717A" }}>
        <span style={depasse ? { color: "#A3261B", fontWeight: 600 } : undefined}>
          {n} {UNITES[sec.unite]}{sec.limite ? ` sur ${sec.limite}` : ""}{depasse ? " · au-delà de la limite" : ""}
        </span>
        <label>Contributeur<br /><Choix valeur={sec.contributeur} vide="Personne" libelle="Contributeur" peutEcrire={modifiable}
          options={contributeurs.map((c) => [c.id, c.nom])} onChange={(v) => maj({ contributeur: v || null })} /></label>
        <label>Échéance<br /><Saisie key={sec.echeance} type="date" valeur={sec.echeance} largeur={150} afficher={dateFr} peutEcrire={modifiable}
          libelle="Échéance" onSauve={(v) => maj({ echeance: v || null })} /></label>
        {modifiable && contenus.length > 0 && (
          <label>Bibliothèque<br /><Choix valeur="" vide="Insérer un contenu…" libelle="Insérer un contenu de la bibliothèque"
            options={contenus.map((c) => [c.id, `${c.categorie_libelle} · ${c.titre}`])} onChange={inserer} /></label>
        )}
        {sec.date_validation
          ? <Pastille niveau="vert">Validée par {sec.validee_par_nom} le {dateFr(sec.date_validation)}</Pastille>
          : <Pastille>À valider</Pastille>}
        {droits.peutValiderSection && (sec.date_validation
          ? <button type="button" style={btnLigne} onClick={() => envoyer(api.post(`propositions/sections/${sec.id}/deverrouiller/`))}>Déverrouiller</button>
          : <button type="button" style={btnLigne} onClick={() => maj({ texte: valeur }).then((ok) => ok && envoyer(api.post(`propositions/sections/${sec.id}/valider/`)))}>Valider la section</button>)}
      </div>
    </Carte>
  );
}

// ─── Budget ───────────────────────────────────────────────────────────────────

const LIGNE = { categorie: "activites", libelle: "", activite: "", unite: "", quantite: "1", cout_unitaire: "", cofinance: "" };

function Budget({ p, droits, envoyer }) {
  const [form, setForm] = useState(LIGNE);
  const b = p.budget;
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("propositions/lignes/", { ...form, proposition: p.id, cout_unitaire: form.cout_unitaire || 0, cofinance: form.cofinance || 0 }))
      .then((ok) => ok && setForm({ ...LIGNE, categorie: form.categorie }));
  };
  const exporter = () => exporterCsv(`budget-${p.reference}.csv`, [
    ["Catégorie", "Libellé", "Activité", "Unité", "Quantité", "Coût unitaire (FCFA)", "Montant (FCFA)", "Cofinancé (FCFA)", "Demandé au bailleur (FCFA)"],
    ...p.lignes.map((l) => [l.categorie_libelle, l.libelle, l.activite, l.unite, l.quantite, l.cout_unitaire, l.montant, l.cofinance, l.montant - l.cofinance]),
    [], ["Coûts directs", "", "", "", "", "", b.directs], [`Frais indirects (${Number(p.taux_indirects).toLocaleString("fr-FR")} %)`, "", "", "", "", "", b.indirects],
    ["Total", "", "", "", "", "", b.total, b.cofinancement, b.demande],
    ...(b.en_devise ? [[`Total en ${p.devise} (1 ${p.devise} = ${p.taux_change} FCFA)`, "", "", "", "", "", b.en_devise.total, b.en_devise.cofinancement, b.en_devise.demande]] : []),
  ]);
  return (
    <div>
      <div style={grilleChiffres}>
        <Chiffre libelle="Coûts directs">{fcfa(b.directs)} FCFA</Chiffre>
        <Chiffre libelle={`Frais indirects (${Number(p.taux_indirects).toLocaleString("fr-FR")} %)`}>{fcfa(b.indirects)} FCFA</Chiffre>
        <Chiffre libelle="Total" note={b.en_devise ? devise(b.en_devise.total, p) : undefined}>{fcfa(b.total)} FCFA</Chiffre>
        <Chiffre libelle="Cofinancement">{fcfa(b.cofinancement)} FCFA</Chiffre>
        <Chiffre libelle="Demandé au bailleur" note={b.en_devise ? devise(b.en_devise.demande, p) : undefined}>{fcfa(b.demande)} FCFA</Chiffre>
      </div>
      {droits.peutRediger && (
        <Carte titre="Ajouter une ligne" style={{ marginBottom: "1rem" }}>
          <form onSubmit={ajouter} style={formLigne}>
            <label>Catégorie<br /><Choix valeur={form.categorie} libelle="Catégorie" options={Object.entries(CATEGORIES_BUDGET)} onChange={(categorie) => setForm({ ...form, categorie })} /></label>
            <label>Libellé<br /><input required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={s.champ} /></label>
            <label>Activité<br /><input value={form.activite} onChange={(e) => setForm({ ...form, activite: e.target.value })} style={s.champ} /></label>
            <label>Unité<br /><input value={form.unite} onChange={(e) => setForm({ ...form, unite: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
            <label>Quantité<br /><input type="number" min="0.01" step="0.01" required value={form.quantite} onChange={(e) => setForm({ ...form, quantite: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
            <label>Coût unitaire (FCFA)<br /><input type="number" min="0" required value={form.cout_unitaire} onChange={(e) => setForm({ ...form, cout_unitaire: e.target.value })} style={{ ...s.champ, width: "120px" }} /></label>
            <label>Part cofinancée (FCFA)<br /><input type="number" min="0" value={form.cofinance} onChange={(e) => setForm({ ...form, cofinance: e.target.value })} style={{ ...s.champ, width: "120px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Ajouter</button>
          </form>
        </Carte>
      )}
      <Carte titre="Lignes du budget">
        <Tableau vide="Aucune ligne." colonnes={["Catégorie", "Libellé", "Activité", "Quantité", "Coût unitaire", "Montant", "Cofinancé", ""]}
          lignes={p.lignes.map((l) => [l.categorie_libelle, l.libelle, texte(l.activite), `${Number(l.quantite).toLocaleString("fr-FR")} ${l.unite}`.trim(),
            fcfa(l.cout_unitaire), fcfa(l.montant), fcfa(l.cofinance),
            droits.peutRediger ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`propositions/lignes/${l.id}/`))}>Supprimer</button> : ""])} />
        <div style={{ display: "flex", gap: "10px", alignItems: "center", marginTop: "10px" }}>
          <button type="button" style={s.btnSecondaire} onClick={exporter}>Exporter pour Excel</button>
          <span style={s.note}>Montants en FCFA ; le taux de frais indirects, la devise et le taux de change se règlent dans Informations.</span>
        </div>
      </Carte>
    </div>
  );
}

// ─── Conformité ───────────────────────────────────────────────────────────────

function Conformite({ p, droits, envoyer }) {
  const [libelle, setLibelle] = useState("");
  const cochable = ["redaction", "de"].includes(p.statut) && ROLES_REDACTION.includes(droits.role);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("propositions/criteres/", { proposition: p.id, libelle })).then((ok) => ok && setLibelle(""));
  };
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem" }}>
      <Carte titre="Contrôles automatiques">
        {p.controles.map((c) => (
          <Ligne key={c.code} libelle={c.libelle}><Pastille niveau={c.ok ? "vert" : "rouge"}>{c.ok ? "Conforme" : "À corriger"}</Pastille></Ligne>
        ))}
      </Carte>
      <Carte titre="Liste de contrôle avant soumission">
        {p.criteres.map((c) => (
          <div key={c.id} style={{ display: "flex", gap: "8px", alignItems: "center", padding: "6px 0", fontSize: "14px" }}>
            <input type="checkbox" checked={c.coche} disabled={!cochable} aria-label={c.libelle}
              onChange={(e) => envoyer(api.patch(`propositions/criteres/${c.id}/`, { coche: e.target.checked }))} />
            <span style={{ flex: 1 }}>{c.libelle}</span>
            {c.coche && <span style={s.note}>{c.coche_par_nom}, {dateFr(c.date_coche)}</span>}
            {droits.peutRediger && !c.coche && <button type="button" style={btnLigne} onClick={() => envoyer(api.delete(`propositions/criteres/${c.id}/`))}>Retirer</button>}
          </div>
        ))}
        {droits.peutRediger && (
          <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "8px" }}>
            <label>Nouveau critère<br /><input required value={libelle} onChange={(e) => setLibelle(e.target.value)} style={{ ...s.champ, minWidth: "240px" }} /></label>
            <button type="submit" style={s.btnSecondaire}>Ajouter</button>
          </form>
        )}
        <div style={{ ...s.note, marginTop: "8px" }}>La DE ne valide qu'avec tous les contrôles conformes et tous les critères cochés.</div>
      </Carte>
    </div>
  );
}

// ─── Informations ─────────────────────────────────────────────────────────────

const CHAMPS = [["intitule", "Intitulé", "text"], ["appel", "Référence de l'appel", "text"], ["date_limite", "Date limite de dépôt", "date"],
  ["debut_prevu", "Début prévu", "date"], ["fin_prevue", "Fin prévue", "date"], ["plafond", "Plafond de l'appel (FCFA)", "number"],
  ["taux_indirects", "Frais indirects (%)", "number"], ["taux_change", "Taux de change (FCFA pour 1 unité)", "number"]];

function Informations({ p, droits, envoyer }) {
  const maj = (corps) => envoyer(api.patch(`propositions/propositions/${p.id}/`, corps));
  const vide = { date: null, number: null, text: "" };
  return (
    <Carte titre="Informations">
      {CHAMPS.map(([champ, libelle, type]) => (
        <Ligne key={champ} libelle={libelle}>
          <Saisie key={`${champ}${p[champ]}`} type={type} valeur={p[champ]} largeur={type === "text" ? 260 : 150}
            afficher={type === "date" ? dateFr : champ === "plafond" ? fcfa : undefined} peutEcrire={droits.peutRediger} libelle={libelle}
            onSauve={(v) => maj({ [champ]: v === "" ? (champ === "taux_indirects" ? 0 : vide[type]) : v })} />
        </Ligne>
      ))}
      <Ligne libelle="Type"><Choix valeur={p.type} libelle="Type" peutEcrire={droits.peutRediger} options={Object.entries(TYPES)} onChange={(type) => maj({ type })} /></Ligne>
      <Ligne libelle="Devise du bailleur"><Choix valeur={p.devise} libelle="Devise" peutEcrire={droits.peutRediger} options={Object.entries(DEVISES)} onChange={(d) => maj({ devise: d, ...(d === "XOF" ? { taux_change: 1 } : {}) })} /></Ligne>
      <Ligne libelle="Modèle">{texte(p.modele_nom)}{p.plafond_indirects !== null && p.plafond_indirects !== undefined ? ` (frais indirects ≤ ${p.plafond_indirects} %)` : ""}</Ligne>
      <Ligne libelle="Rédacteur">{texte(p.redacteur_nom)}</Ligne>
      {!droits.enRedaction && <div style={{ ...s.note, marginTop: "8px" }}>Hors rédaction, la proposition ne se modifie plus.</div>}
    </Carte>
  );
}
