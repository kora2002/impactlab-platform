import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { btnLigne, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { CATEGORIES, DOCUMENTS, MULTIPART, NIVEAUX, QUALITES, STATUTS, THEMES, corpsMultipart } from "./outils";

// Éthique, alertes et conflits d'intérêts (IMPACT'LAB 360, module M21). Les onglets dépendent du rôle et de l'habilitation.
export default function Ethique() {
  const [params, setParams] = useSearchParams();
  const role = useAuth().utilisateur?.role;
  const moi = useDonnees("ethique/moi/");
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Éthique et alertes</h1>
          <p style={s.sousTitre}>Engagements annuels, déclarations d'intérêts, dispositif d'alerte et son registre</p>
        </div>
        <Link to="/signaler" style={s.lien}>Signaler un manquement en toute confidentialité →</Link>
      </div>
      <Etat ressource={moi}>
        {(m) => {
          const habilite = Boolean(m.habilitation), pilote = habilite || role === "direction";
          const onglets = [
            { id: "moi", libelle: "Mon espace", Contenu: MonEspace, visible: true },
            { id: "alertes", libelle: "Alertes", Contenu: Alertes, visible: habilite },
            { id: "conflits", libelle: "Conflits d'intérêts", Contenu: Conflits, visible: pilote },
            { id: "campagne", libelle: "Campagne", Contenu: Campagne, visible: pilote },
            { id: "statistiques", libelle: "Statistiques", Contenu: Statistiques, visible: pilote },
            { id: "habilitations", libelle: "Habilitations", Contenu: Habilitations, visible: role === "direction" },
          ].filter((o) => o.visible);
          const actif = onglets.find((o) => o.id === params.get("onglet")) || onglets[0];
          const { Contenu } = actif;
          return (
            <>
              {onglets.length > 1 && (
                <div style={{ marginBottom: "1rem" }}>
                  <Onglets onglets={onglets} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques de l'éthique" />
                </div>
              )}
              <Contenu role={role} moi={m} rechargerMoi={moi.recharger} />
            </>
          );
        }}
      </Etat>
    </div>
  );
}

const annees = () => { const a = new Date().getFullYear(); return [a, a - 1, a - 2].map((x) => [x, String(x)]); };
const ouiNon = (v) => (v ? <Pastille niveau="vert">Oui</Pastille> : <Pastille niveau="orange">Non</Pastille>);

function useEnvoi(apres) {
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then((r) => { setErreur(""); apres?.(); return r || true; })
    .catch((err) => { setErreur(messageErreur(err)); return false; });
  return [erreur, envoyer];
}

// ─── Mon espace ───────────────────────────────────────────────────────────────

function MonEspace({ moi, rechargerMoi }) {
  const options = useDonnees("ethique/declarations/options/");
  const [erreur, envoyer] = useEnvoi(rechargerMoi);
  const [annuelle, setAnnuelle] = useState({ aucun: true, interets: "" });
  const [ponctuelle, setPonctuelle] = useState({ objet: "fournisseur", id: "", interets: "" });

  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {moi.habilitation && <div style={s.succes}>Vous êtes habilité(e) : {moi.habilitation.toLowerCase()}.</div>}
      <Carte titre={`Mes engagements ${moi.annee}`}>
        <div style={{ display: "grid", gap: "10px" }}>
          {Object.entries(DOCUMENTS).map(([cle, libelle]) => (
            <div key={cle} style={{ ...formLigne, alignItems: "center", fontSize: "14px", color: "var(--texte)" }}>
              <strong style={{ minWidth: "130px" }}>{libelle}</strong>
              {moi.documents[cle] ? <a href={moi.documents[cle]} target="_blank" rel="noreferrer" style={s.lien}>Lire le document</a>
                : <span style={s.note}>Pas encore déposé par la Direction</span>}
              {moi.signatures[cle] ? <Pastille niveau="vert">Signé le {dateFr(moi.signatures[cle])}</Pastille>
                : moi.documents[cle] && (
                  <button type="button" style={s.btnSecondaire} onClick={() => envoyer(api.post("ethique/signatures/", { document: cle }))}>
                    J'ai lu et j'accepte le document
                  </button>)}
            </div>
          ))}
        </div>
      </Carte>

      <Carte titre={`Déclaration d'intérêts ${moi.annee}`}>
        {moi.declaration_annuelle ? <Pastille niveau="vert">Faite</Pastille> : (
          <form style={{ display: "grid", gap: "10px", fontSize: "14px" }} onSubmit={(e) => {
            e.preventDefault();
            envoyer(api.post("ethique/declarations/", { type: "annuelle", ...annuelle }));
          }}>
            <label style={{ display: "flex", gap: "8px", alignItems: "center" }}>
              <input type="radio" checked={annuelle.aucun} onChange={() => setAnnuelle({ ...annuelle, aucun: true })} />
              Je n'ai aucun intérêt susceptible de créer un conflit avec IMPACT'LAB.
            </label>
            <label style={{ display: "flex", gap: "8px", alignItems: "center" }}>
              <input type="radio" checked={!annuelle.aucun} onChange={() => setAnnuelle({ ...annuelle, aucun: false })} />
              Je déclare les intérêts suivants :
            </label>
            {!annuelle.aucun && <textarea rows={3} required value={annuelle.interets} onChange={(e) => setAnnuelle({ ...annuelle, interets: e.target.value })}
              placeholder="Fonctions, participations, liens familiaux avec des fournisseurs, partenaires ou bénéficiaires…" style={{ ...s.champ, width: "100%" }} />}
            <div><button type="submit" style={s.btnPrimaire}>Déclarer</button></div>
          </form>
        )}
      </Carte>

      <Carte titre="Déclarer un conflit ponctuel">
        <Etat ressource={options}>
          {(o) => {
            const liste = ponctuelle.objet === "fournisseur" ? o.fournisseurs : o.intervenants;
            return (
              <form style={formLigne} onSubmit={(e) => {
                e.preventDefault();
                envoyer(api.post("ethique/declarations/", { type: "ponctuelle", [ponctuelle.objet]: ponctuelle.id, interets: ponctuelle.interets }))
                  .then((ok) => ok && setPonctuelle({ ...ponctuelle, id: "", interets: "" }));
              }}>
                <label>Avec<br /><Choix valeur={ponctuelle.objet} libelle="Type d'objet" options={[["fournisseur", "Un fournisseur"], ["intervenant", "Un consultant ou intervenant"]]}
                  onChange={(objet) => setPonctuelle({ ...ponctuelle, objet, id: "" })} /></label>
                <label>Lequel<br /><Choix valeur={ponctuelle.id} vide="Choisir…" libelle="Objet du conflit" options={liste.map((x) => [x.id, x.nom])}
                  onChange={(id) => setPonctuelle({ ...ponctuelle, id })} /></label>
                <label>Nature du lien<br /><input required value={ponctuelle.interets} onChange={(e) => setPonctuelle({ ...ponctuelle, interets: e.target.value })}
                  placeholder="Parent, associé, ancien employeur…" style={{ ...s.champ, minWidth: "240px" }} /></label>
                <button type="submit" style={s.btnPrimaire} disabled={!ponctuelle.id}>Déclarer</button>
              </form>
            );
          }}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>Une fois déclaré, vous ne pouvez plus agir sur les commandes de ce fournisseur ni trancher les livrables de cet intervenant. Seule la Direction peut retirer une déclaration.</div>
      </Carte>

      <Carte titre="Mes déclarations">
        <Tableau vide="Aucune déclaration." colonnes={["Date", "Type", "Objet", "Intérêts"]}
          lignes={moi.declarations.map((d) => [dateFr(d.date), d.type === "annuelle" ? `Annuelle ${d.annee}` : "Ponctuelle", d.objet || "—", d.aucun ? "Aucun conflit" : d.interets])} />
      </Carte>
      <Carte titre="Mes formations">
        <Tableau vide="Aucune formation notée." colonnes={["Date", "Thème", "Intitulé", "Organisme"]}
          lignes={moi.formations.map((f) => [dateFr(f.date), THEMES[f.theme], f.intitule, f.organisme || "—"])} />
      </Carte>
    </div>
  );
}

// ─── Alertes (registre, habilités seulement) ──────────────────────────────────

function Alertes() {
  const [statut, setStatut] = useState("");
  const ressource = useDonnees("ethique/alertes/", statut ? { statut } : undefined);
  return (
    <Carte>
      <label style={{ fontSize: "13px", color: "var(--texte-doux)" }}>Statut<br />
        <Choix valeur={statut} vide="Tous" libelle="Statut des alertes" options={Object.entries(STATUTS).map(([k, [l]]) => [k, l])} onChange={setStatut} />
      </label>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(alertes) => (
            <Tableau vide="Aucune alerte." colonnes={["Numéro", "Reçue le", "Catégorie", "Statut", "Niveau", "Prochaine échéance"]}
              lignes={alertes.map((a) => [<Link key="n" to={`/ethique/alertes/${a.id}`} style={s.lien}>{a.numero}</Link>, dateFr(a.date_reception),
                CATEGORIES[a.categorie], <Pastille key="s" niveau={STATUTS[a.statut][1]}>{STATUTS[a.statut][0]}</Pastille>, a.niveau ? NIVEAUX[a.niveau] : "—",
                a.echeance ? <span key="e">{a.echeance.libelle} : {dateFr(a.echeance.date)} {a.retard && <Pastille niveau="rouge">En retard</Pastille>}</span> : "—"])} />
          )}
        </Etat>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>Les alertes où vous êtes mis(e) en cause n'apparaissent pas. Chaque ouverture de fiche est inscrite au journal.</div>
    </Carte>
  );
}

// ─── Conflits d'intérêts (Direction et habilités) ─────────────────────────────

const DECLARATION = { type: "ponctuelle", mandat: "", resolution: "", aucun: false, interets: "" };

function Conflits({ role }) {
  const ressource = useDonnees("ethique/declarations/");
  const options = useDonnees("ethique/declarations/options/");
  const [form, setForm] = useState(DECLARATION);
  const [erreur, envoyer] = useEnvoi(ressource.recharger);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte titre="Déclarer pour un mandataire">
        <Etat ressource={options}>
          {(o) => (
            <form style={formLigne} onSubmit={(e) => {
              e.preventDefault();
              const corps = { ...form, resolution: form.type === "ponctuelle" ? form.resolution : null };
              envoyer(api.post("ethique/declarations/", corps)).then((ok) => ok && setForm(DECLARATION));
            }}>
              <label>Mandataire<br /><Choix valeur={form.mandat} vide="Choisir…" libelle="Mandataire" options={(o.mandats || []).map((m) => [m.id, m.nom])} onChange={(mandat) => setForm({ ...form, mandat })} /></label>
              <label>Type<br /><Choix valeur={form.type} libelle="Type de déclaration" options={[["ponctuelle", "Sur une résolution"], ["annuelle", "Annuelle"]]} onChange={(type) => setForm({ ...form, type })} /></label>
              {form.type === "ponctuelle" ? (
                <label>Résolution<br /><Choix valeur={form.resolution} vide="Choisir…" libelle="Résolution" options={(o.resolutions || []).map((r) => [r.id, r.nom])} onChange={(resolution) => setForm({ ...form, resolution })} /></label>
              ) : (
                <label style={{ display: "flex", gap: "6px", alignItems: "center" }}><input type="checkbox" checked={form.aucun} onChange={(e) => setForm({ ...form, aucun: e.target.checked })} />Aucun conflit</label>
              )}
              {!(form.type === "annuelle" && form.aucun) && (
                <label>{form.type === "ponctuelle" ? "Nature du lien" : "Intérêts"}<br /><input required value={form.interets} onChange={(e) => setForm({ ...form, interets: e.target.value })} style={{ ...s.champ, minWidth: "240px" }} /></label>
              )}
              <button type="submit" style={s.btnPrimaire} disabled={!form.mandat}>Déclarer</button>
            </form>
          )}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>Les mandataires n'ont pas de compte : leur déclaration se saisit ici. Un conflit sur une résolution écarte leur vote.</div>
      </Carte>
      <Carte titre="Toutes les déclarations">
        <Etat ressource={ressource}>
          {(declarations) => (
            <Tableau vide="Aucune déclaration." colonnes={["Date", "Déclarant", "Type", "Objet", "Intérêts", ""]}
              lignes={declarations.map((d) => [dateFr(d.date), d.declarant, d.type === "annuelle" ? `Annuelle ${d.annee}` : "Ponctuelle", d.objet || "—",
                d.aucun ? "Aucun conflit" : d.interets,
                role === "direction" ? <button key="x" type="button" style={btnLigne} onClick={() => window.confirm("Supprimer cette déclaration (erreur de saisie) ?")
                  && envoyer(api.delete(`ethique/declarations/${d.id}/`))}>Supprimer</button> : ""])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

// ─── Campagne annuelle et formations ──────────────────────────────────────────

const FORMATION = { compte: "", theme: "peas", intitule: "", date: aujourdHui(), organisme: "" };

function Campagne({ role }) {
  const [annee, setAnnee] = useState(String(new Date().getFullYear()));
  const campagne = useDonnees("ethique/campagne/", { annee });
  const formations = useDonnees("ethique/formations/", { annee });
  const comptes = useDonnees("ethique/comptes/");
  const [form, setForm] = useState(FORMATION);
  const recharger = () => { campagne.recharger(); formations.recharger(); };
  const [erreur, envoyer] = useEnvoi(recharger);
  const deposer = (cle, fichier) => fichier && envoyer(api.put("ethique/reglage/", corpsMultipart({ [cle]: fichier }), MULTIPART));
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <label style={{ fontSize: "13px", color: "var(--texte-doux)" }}>Année<br />
        <Choix valeur={annee} libelle="Année de la campagne" options={annees()} onChange={setAnnee} />
      </label>
      <Etat ressource={campagne}>
        {(c) => (
          <>
            <div style={grilleChiffres}>
              <Chiffre libelle="Code éthique signé" note={`${c.comptes} comptes actifs`}>{c.taux.code ?? "—"} %</Chiffre>
              <Chiffre libelle="Politique PEAS signée">{c.taux.peas ?? "—"} %</Chiffre>
              <Chiffre libelle="Déclaration d'intérêts faite">{c.taux.declaration ?? "—"} %</Chiffre>
              <Chiffre libelle="Formés à la PEAS dans l'année">{c.taux.formation_peas ?? "—"} %</Chiffre>
            </div>
            <Carte titre="Documents à signer">
              {Object.entries(DOCUMENTS).map(([cle, libelle]) => (
                <div key={cle} style={{ ...formLigne, alignItems: "center", marginBottom: "8px", fontSize: "14px", color: "var(--texte)" }}>
                  <strong style={{ minWidth: "130px" }}>{libelle}</strong>
                  {c.documents[cle] ? <a href={c.documents[cle]} target="_blank" rel="noreferrer" style={s.lien}>Version en vigueur</a> : <span style={s.note}>Non déposé</span>}
                  {role === "direction" && <label style={s.note}>Déposer une nouvelle version : <input type="file" accept=".pdf,.doc,.docx" aria-label={`Déposer le ${libelle}`} onChange={(e) => deposer(cle, e.target.files[0])} /></label>}
                </div>
              ))}
            </Carte>
            <Carte titre={`Comptes actifs — ${c.annee}`}>
              <Tableau vide="Aucun compte actif." colonnes={["Nom", "Rôle", "Code éthique", "Politique PEAS", "Déclaration", "Formé PEAS"]}
                lignes={c.lignes.map((l) => [l.nom, l.role, l.code ? dateFr(l.code) : ouiNon(false), l.peas ? dateFr(l.peas) : ouiNon(false), ouiNon(l.declaration), ouiNon(l.formation_peas)])} />
            </Carte>
          </>
        )}
      </Etat>
      <Carte titre="Formations">
        <Etat ressource={comptes}>
          {(liste) => (
            <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("ethique/formations/", form)).then((ok) => ok && setForm(FORMATION)); }}>
              <label>Personne<br /><Choix valeur={form.compte} vide="Choisir…" libelle="Personne formée" options={liste.map((x) => [x.id, x.nom])} onChange={(compte) => setForm({ ...form, compte })} /></label>
              <label>Thème<br /><Choix valeur={form.theme} libelle="Thème" options={Object.entries(THEMES)} onChange={(theme) => setForm({ ...form, theme })} /></label>
              <label>Intitulé<br /><input required value={form.intitule} onChange={(e) => setForm({ ...form, intitule: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
              <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
              <label>Organisme<br /><input value={form.organisme} onChange={(e) => setForm({ ...form, organisme: e.target.value })} style={s.champ} /></label>
              <button type="submit" style={s.btnPrimaire} disabled={!form.compte}>Noter</button>
            </form>
          )}
        </Etat>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={formations}>
            {(liste) => (
              <Tableau vide="Aucune formation notée cette année." colonnes={["Date", "Personne", "Thème", "Intitulé", "Organisme", ""]}
                lignes={liste.map((f) => [dateFr(f.date), f.compte_nom, THEMES[f.theme], f.intitule, f.organisme || "—",
                  <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`ethique/formations/${f.id}/`))}>Supprimer</button>])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

// ─── Statistiques anonymisées ─────────────────────────────────────────────────

function Statistiques() {
  const [annee, setAnnee] = useState(String(new Date().getFullYear()));
  const ressource = useDonnees("ethique/statistiques/", { annee });
  const repartition = (lignes, libelles) => lignes.filter((l) => l.nombre).map((l) => [libelles ? libelles(l) : l.libelle, l.nombre]);
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <label style={{ fontSize: "13px", color: "var(--texte-doux)" }}>Année de réception<br />
        <Choix valeur={annee} libelle="Année" options={annees()} onChange={setAnnee} />
      </label>
      <Etat ressource={ressource}>
        {(st) => (
          <>
            <div style={grilleChiffres}>
              <Chiffre libelle="Alertes reçues">{st.total}</Chiffre>
              <Chiffre libelle="En retard">{st.en_retard}</Chiffre>
              <Chiffre libelle="Irrecevables">{st.irrecevables}</Chiffre>
              <Chiffre libelle="Délai moyen d'accusé" note="jours calendaires">{st.delai_accuse ?? "—"}</Chiffre>
              <Chiffre libelle="Délai moyen de traitement" note="de la réception à la clôture">{st.delai_traitement ?? "—"}</Chiffre>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "1rem" }}>
              <Carte titre="Par catégorie"><Tableau vide="—" colonnes={["Catégorie", "Alertes"]} lignes={repartition(st.categories)} /></Carte>
              <Carte titre="Par statut"><Tableau vide="—" colonnes={["Statut", "Alertes"]} lignes={repartition(st.statuts)} /></Carte>
              <Carte titre="Par niveau de faute"><Tableau vide="—" colonnes={["Niveau", "Alertes"]} lignes={repartition(st.niveaux, (l) => NIVEAUX[l.cle])} /></Carte>
            </div>
            <div style={s.note}>Chiffres anonymisés : ni numéro de dossier ni nom.</div>
          </>
        )}
      </Etat>
    </div>
  );
}

// ─── Habilitations (Direction) ────────────────────────────────────────────────

function Habilitations() {
  const ressource = useDonnees("ethique/habilitations/");
  const comptes = useDonnees("ethique/comptes/");
  const [form, setForm] = useState({ compte: "", qualite: "referent" });
  const [erreur, envoyer] = useEnvoi(ressource.recharger);
  return (
    <Carte titre="Référent et comité d'éthique">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={comptes}>
        {(liste) => (
          <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("ethique/habilitations/", form)).then((ok) => ok && setForm({ ...form, compte: "" })); }}>
            <label>Compte<br /><Choix valeur={form.compte} vide="Choisir…" libelle="Compte à habiliter" options={liste.map((x) => [x.id, `${x.nom} (${x.role})`])} onChange={(compte) => setForm({ ...form, compte })} /></label>
            <label>Qualité<br /><Choix valeur={form.qualite} libelle="Qualité" options={Object.entries(QUALITES)} onChange={(qualite) => setForm({ ...form, qualite })} /></label>
            <button type="submit" style={s.btnPrimaire} disabled={!form.compte}>Habiliter</button>
          </form>
        )}
      </Etat>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(habilitations) => (
            <Tableau vide="Personne n'est encore habilité : les alertes reçues ne sont lues par personne." colonnes={["Compte", "Qualité", "Depuis le", "Accordée par", ""]}
              lignes={habilitations.map((h) => [h.compte_nom, QUALITES[h.qualite], dateFr(h.date), h.accorde_par_nom || "—",
                <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`ethique/habilitations/${h.id}/`))}>Retirer</button>])} />
          )}
        </Etat>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>Seuls les comptes habilités lisent les alertes, la Direction comprise. Une personne mise en cause dans une alerte en perd l'accès.</div>
    </Carte>
  );
}
