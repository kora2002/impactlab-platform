import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { btnLigne, fcfa } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CONSENTEMENT, EXPORTS, NIVEAU_PAIEMENT, OPERATEURS, dateHeure, useEnvoi } from "./outils";

const ONGLETS = [
  { id: "applications", libelle: "Applications clientes", Contenu: Applications },
  { id: "webhooks", libelle: "Webhooks", Contenu: Webhooks },
  { id: "registre", libelle: "Registre et doublons", Contenu: Registre },
  { id: "comptes", libelle: "Comptes du portail", Contenu: Comptes },
  { id: "paiements", libelle: "Paiements en ligne", Contenu: Paiements, finances: true },
  { id: "fichiers", libelle: "Import et export", Contenu: Fichiers },
];

// Portail et intégrations aux plateformes Impact'Lab (IMPACT'LAB 360, module M24). La Direction voit tout ; les Finances,
// les paiements en ligne à rapprocher. L'onglet vit dans l'adresse.
export default function Integrations() {
  const [params, setParams] = useSearchParams();
  const role = useAuth().utilisateur?.role;
  const choix = useDonnees("portail/choix/");
  const onglets = ONGLETS.filter((o) => role === "direction" || o.finances);
  const actif = onglets.find((o) => o.id === params.get("onglet")) || onglets[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Intégrations et portail</h1>
          <p style={s.sousTitre}>Plateformes de l'écosystème, webhooks, registre partagé des bénéficiaires, extranet et paiements en ligne</p>
        </div>
        <a href={`${api.defaults.baseURL}docs/`} target="_blank" rel="noreferrer" style={s.lien}>Documentation de l'API (OpenAPI) →</a>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={onglets} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des intégrations" />
      </div>
      <Etat ressource={choix}>{(c) => <Contenu choix={c} />}</Etat>
    </div>
  );
}

/** Cases à cocher d'une liste de codes. options : [[code, libellé]]. */
function Cases({ options, valeurs, onChange }) {
  const basculer = (code) => onChange(valeurs.includes(code) ? valeurs.filter((v) => v !== code) : [...valeurs, code]);
  return (
    <span style={{ display: "inline-flex", gap: "10px", flexWrap: "wrap" }}>
      {options.map(([code, libelle]) => (
        <label key={code} style={{ display: "inline-flex", gap: "4px", alignItems: "center", color: "var(--texte)" }}>
          <input type="checkbox" checked={valeurs.includes(code)} onChange={() => basculer(code)} /> {libelle}
        </label>
      ))}
    </span>
  );
}

/** Secret montré une seule fois, après sa création. */
function Secret({ titre, valeur }) {
  if (!valeur) return null;
  return (
    <div style={s.avertissement} role="status">
      {titre} : copiez-la maintenant, elle ne sera plus affichée.
      <div style={{ fontFamily: "monospace", marginTop: "6px", overflowWrap: "anywhere", userSelect: "all" }}>{valeur}</div>
    </div>
  );
}

const libelles = (options, codes) => codes.map((c) => Object.fromEntries(options)[c] || c).join(", ");

// ─── Applications clientes (M24-01) ───────────────────────────────────────────

function Applications({ choix }) {
  const ressource = useDonnees("portail/applications/");
  const [form, setForm] = useState({ nom: "", plateforme: "academy", portees: ["beneficiaires"] });
  const [cle, setCle] = useState("");
  const [erreur, envoyer] = useEnvoi(ressource.recharger);
  const creer = (e) => {
    e.preventDefault();
    envoyer(api.post("portail/applications/", form)).then((r) => r && (setCle(r.data.cle), setForm({ ...form, nom: "" })));
  };
  const revoquer = (a) => window.confirm(`Révoquer la clé de « ${a.nom} » ? La plateforme perd l'accès tout de suite, sans retour possible.`)
    && envoyer(api.post(`portail/applications/${a.id}/revoquer/`));
  return (
    <Carte titre="Plateformes autorisées à lire l'API">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Secret titre="Clé d'API créée" valeur={cle} />
      <form onSubmit={creer} style={formLigne}>
        <label>Nom<br /><input style={s.champ} value={form.nom} required onChange={(e) => setForm({ ...form, nom: e.target.value })} /></label>
        <label>Plateforme<br /><Choix valeur={form.plateforme} libelle="Plateforme" options={choix.plateformes} onChange={(plateforme) => setForm({ ...form, plateforme })} /></label>
        <span>Lecture de<br /><Cases options={choix.portees} valeurs={form.portees} onChange={(portees) => setForm({ ...form, portees })} /></span>
        <button type="submit" style={s.btnPrimaire} disabled={!form.portees.length}>Créer la clé</button>
      </form>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(applications) => (
            <Tableau vide="Aucune plateforme n'a encore de clé." colonnes={["Plateforme", "Clé", "Lecture de", "Créée le", "Dernier usage", "État", ""]}
              lignes={applications.map((a) => [<span key="n"><strong>{a.nom}</strong><br /><span style={s.note}>{a.plateforme_libelle}</span></span>,
                <code key="c">{a.prefixe}…</code>, libelles(choix.portees, a.portees), dateFr(a.cree_le), dateHeure(a.utilise_le),
                a.revoquee_le ? <Pastille key="e" niveau="rouge">Révoquée le {dateFr(a.revoquee_le)}</Pastille> : <Pastille key="e" niveau="vert">Active</Pastille>,
                !a.revoquee_le && <button key="r" type="button" style={btnLigne} onClick={() => revoquer(a)}>Révoquer</button>])} />
          )}
        </Etat>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>
        Une plateforme lit <code>/api/portail/donnees/&lt;objet&gt;/</code> avec l'en-tête <code>X-Cle-Api</code>. Les bénéficiaires n'y figurent
        qu'avec un consentement accordé. La clé n'est gardée qu'en empreinte : une clé perdue se révoque et se recrée.
      </div>
    </Carte>
  );
}

// ─── Webhooks (M24-02) ────────────────────────────────────────────────────────

function Webhooks({ choix }) {
  const ressource = useDonnees("portail/abonnements/");
  const journal = useDonnees("portail/envois/");
  const [form, setForm] = useState({ nom: "", url: "https://", evenements: [] });
  const [secret, setSecret] = useState("");
  const [erreur, envoyer] = useEnvoi(() => { ressource.recharger(); journal.recharger(); });
  const creer = (e) => {
    e.preventDefault();
    envoyer(api.post("portail/abonnements/", form)).then((r) => r && (setSecret(r.data.secret), setForm({ nom: "", url: "https://", evenements: [] })));
  };
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Abonnements">
        {erreur && <div style={s.erreur}>{erreur}</div>}
        <Secret titre="Secret de signature" valeur={secret} />
        <form onSubmit={creer} style={formLigne}>
          <label>Nom<br /><input style={s.champ} value={form.nom} required onChange={(e) => setForm({ ...form, nom: e.target.value })} /></label>
          <label>Adresse appelée<br /><input style={{ ...s.champ, minWidth: "260px" }} type="url" value={form.url} required onChange={(e) => setForm({ ...form, url: e.target.value })} /></label>
          <span>Événements<br /><Cases options={choix.evenements} valeurs={form.evenements} onChange={(evenements) => setForm({ ...form, evenements })} /></span>
          <button type="submit" style={s.btnPrimaire} disabled={!form.evenements.length}>Abonner</button>
        </form>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(abonnements) => (
              <Tableau vide="Aucun abonnement." colonnes={["Nom", "Adresse", "Événements", "État", ""]}
                lignes={abonnements.map((a) => [a.nom, <span key="u" style={{ overflowWrap: "anywhere" }}>{a.url}</span>, libelles(choix.evenements, a.evenements),
                  <Pastille key="e" niveau={a.actif ? "vert" : ""}>{a.actif ? "Actif" : "Suspendu"}</Pastille>,
                  <span key="x" style={{ whiteSpace: "nowrap" }}>
                    <button type="button" style={btnLigne} onClick={() => envoyer(api.post(`portail/abonnements/${a.id}/tester/`))}>Tester</button>
                    <button type="button" style={btnLigne} onClick={() => envoyer(api.patch(`portail/abonnements/${a.id}/`, { actif: !a.actif }))}>{a.actif ? "Suspendre" : "Réactiver"}</button>
                    <button type="button" style={btnLigne} onClick={() => window.confirm(`Supprimer l'abonnement « ${a.nom} » et son journal ?`) && envoyer(api.delete(`portail/abonnements/${a.id}/`))}>Supprimer</button>
                  </span>])} />
            )}
          </Etat>
        </div>
        <div style={{ ...s.note, marginTop: "8px" }}>
          Chaque envoi est un POST JSON. L'en-tête <code>X-Impactlab-Signature</code> vaut <code>sha256=</code> suivi du HMAC-SHA256 du corps avec le
          secret : la plateforme le recalcule pour s'assurer que l'appel vient d'IMPACT'LAB 360.
        </div>
      </Carte>
      <Carte titre="Journal des envois">
        <Etat ressource={journal}>
          {(envois) => (
            <Tableau vide="Aucun envoi pour l'instant." colonnes={["Date", "Abonnement", "Événement", "Résultat"]}
              lignes={envois.slice(0, 100).map((e) => [dateHeure(e.date), e.abonnement_nom, e.evenement,
                e.reussi ? <Pastille key="r" niveau="vert">Reçu ({e.code_http})</Pastille>
                  : <Pastille key="r" niveau="rouge">Échec{e.code_http ? ` (${e.code_http})` : ""} {e.erreur}</Pastille>])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

// ─── Registre des bénéficiaires (M24-03) ──────────────────────────────────────

function Registre({ choix }) {
  const doublons = useDonnees("portail/doublons/");
  const [recherche, setRecherche] = useState("");
  const [saisie, setSaisie] = useState("");
  const registre = useDonnees("portail/registre/", recherche ? { recherche } : undefined);
  const [ouverte, setOuverte] = useState(null);
  const recharger = () => { doublons.recharger(); registre.recharger(); };
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Doublons probables">
        <Etat ressource={doublons}>
          {(groupes) => (groupes.length
            ? groupes.map((g) => <Groupe key={g.fiches.map((f) => f.id).join("-")} groupe={g} apres={recharger} />)
            : <div style={s.note}>Aucune fiche ne partage de téléphone, d'e-mail ni d'identifiant.</div>)}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>
          Téléphones comparés sans indicatif ni espaces, e-mails sans casse, identifiants sans espaces. Fusionner rattache inscriptions, suivis,
          structures, identifiants et consentements à la fiche gardée, complète ses champs vides et garde une copie de la fiche supprimée.
        </div>
      </Carte>
      <Carte titre="Registre : identifiants et consentement">
        <form style={formLigne} onSubmit={(e) => { e.preventDefault(); setRecherche(saisie.trim()); }}>
          <label>Rechercher<br /><input style={s.champ} value={saisie} placeholder="Nom, téléphone, e-mail, identifiant" onChange={(e) => setSaisie(e.target.value)} /></label>
          <button type="submit" style={s.btnSecondaire}>Chercher</button>
        </form>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={registre}>
            {(fiches) => (
              <>
                <Tableau vide="Aucune fiche trouvée." colonnes={["Bénéficiaire", "Téléphone", "E-mail", "Identifiants", "Consentement", ""]}
                  lignes={fiches.map((f) => [<Link key="n" to={`/beneficiaires/${f.id}`} style={s.lien}>{f.nom} {f.prenom}</Link>, f.telephone, texte(f.email),
                    texte(f.identifiants.map((i) => i.valeur).join(", ")), <Consentement key="c" valeur={f.consentement} />,
                    <button key="g" type="button" style={btnLigne} onClick={() => setOuverte(ouverte === f.id ? null : f.id)}>{ouverte === f.id ? "Fermer" : "Gérer"}</button>])} />
                {ouverte && <FicheRegistre id={ouverte} sources={choix.sources} apres={recharger} />}
              </>
            )}
          </Etat>
        </div>
        <div style={{ ...s.note, marginTop: "8px" }}>Les 50 fiches les plus récentes, ou celles de la recherche. Le dernier consentement enregistré fait foi.</div>
      </Carte>
    </div>
  );
}

const Consentement = ({ valeur }) => {
  const [libelle, niveau] = CONSENTEMENT[String(valeur ?? null)];
  return <Pastille niveau={niveau}>{libelle}</Pastille>;
};

function Groupe({ groupe, apres }) {
  const [garde, setGarde] = useState(groupe.fiches[0].id);
  const [erreur, envoyer] = useEnvoi();
  const fusionner = async () => {
    const autres = groupe.fiches.filter((f) => f.id !== garde);
    if (!window.confirm(`Fusionner ${autres.length} fiche(s) dans la fiche n° ${garde} ? Les fiches fusionnées sont supprimées : l'opération ne se défait pas.`)) return;
    for (const f of autres) {
      if (!(await envoyer(api.post("portail/fusions/", { principal: garde, doublon: f.id })))) return;
    }
    apres();
  };
  return (
    <div style={{ border: "1px solid var(--bordure)", borderRadius: "8px", padding: "10px", marginBottom: "10px" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <div style={{ fontSize: "13px", marginBottom: "6px" }}>En commun : <strong>{groupe.criteres.join(", ")}</strong></div>
      <Tableau vide="" colonnes={["Garder", "Fiche", "Téléphone", "E-mail", "Localité", "Créée le"]}
        lignes={groupe.fiches.map((f) => [<input key="g" type="radio" aria-label={`Garder la fiche ${f.id}`} checked={garde === f.id} onChange={() => setGarde(f.id)} />,
          <Link key="n" to={`/beneficiaires/${f.id}`} style={s.lien}>n° {f.id} · {f.nom} {f.prenom}</Link>, f.telephone, texte(f.email), texte(f.localite), dateFr(f.created_at)])} />
      <button type="button" style={{ ...s.btnPrimaire, marginTop: "8px" }} onClick={fusionner}>Fusionner dans la fiche gardée</button>
    </div>
  );
}

function FicheRegistre({ id, sources, apres }) {
  const fiche = useDonnees(`portail/registre/${id}/`);
  const [consentement, setConsentement] = useState({ accorde: "true", source: "papier" });
  const [identifiant, setIdentifiant] = useState({ nature: "Pièce d'identité", valeur: "" });
  const [erreur, envoyer] = useEnvoi(() => { fiche.recharger(); apres(); });
  return (
    <div style={{ borderTop: "1px solid var(--bordure)", marginTop: "12px", paddingTop: "12px" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={fiche}>
        {(f) => (
          <div style={{ display: "grid", gap: "12px" }}>
            <strong>{f.nom} {f.prenom}</strong>
            <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post(`portail/registre/${id}/consentement/`, { ...consentement, accorde: consentement.accorde === "true" })); }}>
              <label>Consentement au partage<br /><Choix valeur={consentement.accorde} libelle="Décision" options={[["true", "Accordé"], ["false", "Retiré"]]} onChange={(accorde) => setConsentement({ ...consentement, accorde })} /></label>
              <label>Recueilli par<br /><Choix valeur={consentement.source} libelle="Source" options={sources} onChange={(source) => setConsentement({ ...consentement, source })} /></label>
              <button type="submit" style={s.btnSecondaire}>Enregistrer</button>
            </form>
            <Tableau vide="Consentement jamais recueilli." colonnes={["Date", "Décision", "Source", "Saisi par"]}
              lignes={f.consentements.map((c) => [dateHeure(c.date), c.accorde ? "Accordé" : "Retiré", c.source_libelle, texte(c.saisi_par_nom)])} />
            <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post(`portail/registre/${id}/identifiants/`, identifiant)).then((ok) => ok && setIdentifiant({ ...identifiant, valeur: "" })); }}>
              <label>Nature<br /><input style={s.champ} value={identifiant.nature} required onChange={(e) => setIdentifiant({ ...identifiant, nature: e.target.value })} /></label>
              <label>Identifiant<br /><input style={s.champ} value={identifiant.valeur} required onChange={(e) => setIdentifiant({ ...identifiant, valeur: e.target.value })} /></label>
              <button type="submit" style={s.btnSecondaire}>Ajouter</button>
            </form>
            <Tableau vide="Aucun identifiant." colonnes={["Nature", "Identifiant", ""]}
              lignes={f.identifiants.map((i) => [i.nature, i.valeur, <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`portail/identifiants/${i.id}/`))}>Retirer</button>])} />
            {f.fusions.length > 0 && (
              <Tableau vide="" colonnes={["Fusion du", "Fiche absorbée", "Par"]}
                lignes={f.fusions.map((x) => [dateHeure(x.date), `n° ${x.doublon.id} · ${x.doublon.nom || ""} ${x.doublon.prenom || ""}`, x.par_nom])} />
            )}
          </div>
        )}
      </Etat>
    </div>
  );
}

// ─── Comptes du portail (M24-04) ──────────────────────────────────────────────

const COMPTE_VIDE = { espace: "membre", fiche: "", identifiant: "", mot_de_passe: "", email: "" };

function Comptes({ choix }) {
  const ressource = useDonnees("portail/comptes/");
  const [form, setForm] = useState(COMPTE_VIDE);
  const fiches = useDonnees(`portail/fiches/${form.espace}/`);
  const [erreur, envoyer] = useEnvoi(ressource.recharger);
  const champ = (nom, libelle, type = "text") => (
    <label>{libelle}<br /><input style={s.champ} type={type} value={form[nom]} required={nom !== "email"} autoComplete="off" onChange={(e) => setForm({ ...form, [nom]: e.target.value })} /></label>
  );
  return (
    <Carte titre="Comptes de l'extranet">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("portail/comptes/", form)).then((ok) => ok && setForm({ ...COMPTE_VIDE, espace: form.espace })); }}>
        <label>Espace<br /><Choix valeur={form.espace} libelle="Espace" options={choix.espaces} onChange={(espace) => setForm({ ...form, espace, fiche: "" })} /></label>
        <label>Fiche<br /><Choix valeur={form.fiche} vide="Choisir…" libelle="Fiche reliée" options={(fiches.data || []).map((f) => [f.id, f.nom])} onChange={(fiche) => setForm({ ...form, fiche })} /></label>
        {champ("identifiant", "Identifiant de connexion")}
        {champ("mot_de_passe", "Mot de passe provisoire", "password")}
        {champ("email", "E-mail", "email")}
        <button type="submit" style={s.btnPrimaire} disabled={!form.fiche}>Ouvrir le compte</button>
      </form>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(comptes) => (
            <Tableau vide="Aucun compte du portail." colonnes={["Titulaire", "Espace", "Identifiant", "Dernière connexion", "Accès", ""]}
              lignes={comptes.map((c) => [c.nom, c.espace_libelle, c.connexion.identifiant, dateHeure(c.connexion.derniere),
                <Pastille key="a" niveau={c.connexion.actif ? "vert" : ""}>{c.connexion.actif ? "Ouvert" : "Fermé"}</Pastille>,
                <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.patch(`portail/comptes/${c.id}/`, { actif: !c.connexion.actif }))}>{c.connexion.actif ? "Fermer" : "Rouvrir"}</button>])} />
          )}
        </Etat>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>
        Le titulaire se connecte sur la page de connexion habituelle ; il arrive sur <code>/portail</code> et n'y voit que ses propres données, en
        lecture. Membres et donateurs y paient aussi en ligne. Donnez-lui le mot de passe provisoire : il le change depuis son espace.
      </div>
    </Carte>
  );
}

// ─── Paiements en ligne (M24-05) ──────────────────────────────────────────────

function Paiements() {
  const ressource = useDonnees("portail/paiements/");
  return (
    <Carte titre="Paiements en ligne et rapprochement">
      <div style={s.avertissement}>
        Paiements simulés : l'agrégateur Mobile Money (Orange Money, MTN MoMo, Moov Money, Wave) n'est pas encore branché, aucun argent ne circule.
      </div>
      <Etat ressource={ressource}>
        {(paiements) => (
          <Tableau vide="Aucun paiement en ligne." colonnes={["Référence", "Date", "Payeur", "Objet", "Opérateur", "Montant (FCFA)", "État", "Enregistré comme", "Relevé", "Rapproché"]}
            lignes={paiements.map((p) => [p.reference, dateHeure(p.cree_le), p.payeur, p.objet_libelle, OPERATEURS[p.operateur], fcfa(p.montant),
              <Pastille key="e" niveau={NIVEAU_PAIEMENT[p.statut]}>{p.statut_libelle}</Pastille>, texte(p.suite.enregistrement),
              p.statut !== "confirme" ? "—" : texte(p.suite.releve || "Aucun portefeuille Mobile Money actif"), p.suite.rapproche ? "Oui" : "Non"])} />
        )}
      </Etat>
      <div style={{ ...s.note, marginTop: "8px" }}>
        Une confirmation crée la cotisation (avec son reçu) ou le don (contrôle éthique compris), puis une ligne sur le relevé du premier
        portefeuille Mobile Money actif. Rapprochez-la depuis la <Link to="/finances/tresorerie" style={s.lien}>Trésorerie</Link>.
      </div>
    </Carte>
  );
}

// ─── Import et export (M24-06) ────────────────────────────────────────────────

function Fichiers() {
  const [fichier, setFichier] = useState(null);
  const [rapport, setRapport] = useState(null);
  const [erreur, envoyer] = useEnvoi();
  const importer = (e) => {
    e.preventDefault();
    const corps = new FormData();
    corps.append("fichier", fichier);
    envoyer(api.post("portail/import/beneficiaires/", corps, { headers: { "Content-Type": "multipart/form-data" } })).then((r) => r && setRapport(r.data));
  };
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Exporter">
        <Tableau vide="" colonnes={["Objet", "Fichiers"]}
          lignes={Object.entries(EXPORTS).map(([code, libelle]) => [libelle, <span key="f" style={{ whiteSpace: "nowrap" }}>
            <button type="button" style={btnLigne} onClick={() => telecharger(`portail/export/${code}/csv/`, `${code}.csv`)}>CSV (Excel)</button>
            <button type="button" style={btnLigne} onClick={() => telecharger(`portail/export/${code}/json/`, `${code}.json`)}>JSON</button>
          </span>])} />
      </Carte>
      <Carte titre="Importer des bénéficiaires (CSV)">
        {erreur && <div style={s.erreur}>{erreur}</div>}
        <form style={formLigne} onSubmit={importer}>
          <input type="file" accept=".csv,text/csv" aria-label="Fichier CSV" onChange={(e) => { setFichier(e.target.files[0] || null); setRapport(null); }} />
          <button type="submit" style={s.btnPrimaire} disabled={!fichier}>Importer</button>
        </form>
        <div style={{ ...s.note, marginTop: "8px" }}>
          Colonnes : <code>nom;prenom;genre;telephone</code> (obligatoires), puis <code>email;localite;identifiant;consentement</code> (oui ou non).
          Séparateur point-virgule ou virgule, UTF-8 ou format Excel. Une ligne déjà présente au registre ou répétée dans le fichier n'est pas créée.
          Pour un import Excel ou depuis une API, voir aussi <Link to="/beneficiaires" style={s.lien}>Bénéficiaires</Link> et <Link to="/connecteurs" style={s.lien}>Connecteurs</Link>.
        </div>
        {rapport && (
          <div style={{ marginTop: "12px", display: "grid", gap: "10px" }}>
            <div style={s.succes}>{rapport.crees} fiche(s) créée(s), {rapport.doublons.length} doublon(s) écarté(s), {rapport.erreurs.length} ligne(s) en erreur.</div>
            <Tableau vide="" colonnes={["Ligne", "Nom", "Doublon écarté"]} lignes={rapport.doublons.map((d) => [d.ligne, d.nom, d.motif])} />
            <Tableau vide="" colonnes={["Ligne", "Nom", "Erreur"]} lignes={rapport.erreurs.map((d) => [d.ligne, d.nom, d.motif])} />
          </div>
        )}
      </Carte>
    </div>
  );
}
