import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Alertes } from "../opportunites/ui";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CATEGORIES, ETAPES, NIVEAU_ETAPE, NIVEAU_STATUT, QUADRANTS, RISQUES, ROLES_SAISIE, SANTE, STATUTS, TYPES_CONVENTION } from "./outils";

const ONGLETS = [
  { id: "partenaires", libelle: "Partenaires", Contenu: Partenaires },
  { id: "conventions", libelle: "Conventions", Contenu: Conventions },
  { id: "echeances", libelle: "Échéances et visibilité", Contenu: Echeances },
  { id: "reglages", libelle: "Réglages", Contenu: Reglages },
];

// Partenariats et conventions (IMPACT'LAB 360, module M31). L'onglet vit dans l'adresse.
export default function Partenariats() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Partenariats et conventions</h1>
          <p style={s.sousTitre}>Registre des partenaires, cycle de vie du partenariat, conventions et leurs obligations, sous-subventions et évaluation annuelle</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des partenariats" />
      </div>
      <Contenu role={role} />
    </div>
  );
}

const Risque = ({ niveau }) => (niveau ? <Pastille niveau={RISQUES[niveau][1]}>{RISQUES[niveau][0]}</Pastille> : "—");
const Sante = ({ sante }) => (sante ? <Pastille niveau={SANTE[sante.niveau]}>{sante.score} / 100</Pastille> : "—");

// ─── Partenaires ──────────────────────────────────────────────────────────────

function Partenaires({ role }) {
  const [filtres, setFiltres] = useState({ categorie: "", etape: "" });
  const params = Object.fromEntries(Object.entries(filtres).filter(([, v]) => v));
  const ressource = useDonnees("partenariats/partenaires/", Object.keys(params).length ? params : undefined);
  return (
    <div>
      {ROLES_SAISIE.includes(role) && <NouveauPartenaire />}
      <Carte>
        <div style={formLigne}>
          <label style={{ fontSize: "13px", color: "#71717A" }}>Catégorie<br />
            <Choix valeur={filtres.categorie} vide="Toutes" libelle="Catégorie" options={Object.entries(CATEGORIES)} onChange={(categorie) => setFiltres({ ...filtres, categorie })} />
          </label>
          <label style={{ fontSize: "13px", color: "#71717A" }}>Étape<br />
            <Choix valeur={filtres.etape} vide="Toutes" libelle="Étape" options={Object.entries(ETAPES)} onChange={(etape) => setFiltres({ ...filtres, etape })} />
          </label>
        </div>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(partenaires) => (
              <div>
                <Tableau vide="Aucun partenaire." colonnes={["Partenaire", "Catégorie", "Étape", "Capacités", "Santé", "Alertes"]}
                  lignes={partenaires.map((p) => [<Link key="n" to={`/partenariats/partenaires/${p.id}`} style={s.lien}>{p.nom}{p.sigle ? ` (${p.sigle})` : ""}</Link>,
                    p.categorie_libelle, <Pastille key="e" niveau={NIVEAU_ETAPE[p.etape]}>{p.etape_libelle}</Pastille>,
                    <Risque key="r" niveau={p.niveau_risque} />, <Sante key="s" sante={p.sante} />, <Alertes key="a" liste={p.alertes} />])} />
                <Cartographie partenaires={partenaires} />
              </div>
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

function Cartographie({ partenaires }) {
  const places = partenaires.filter((p) => p.quadrant);
  return (
    <div style={{ marginTop: "1.25rem" }}>
      <h3 style={{ fontSize: "15px", fontWeight: 600, marginBottom: "8px" }}>Cartographie influence / intérêt</h3>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "8px" }}>
        {QUADRANTS.map((q) => (
          <div key={q} style={{ border: "1px solid #E4E4E7", borderRadius: "8px", padding: "10px", minHeight: "70px" }}>
            <div style={{ fontSize: "13px", fontWeight: 600, marginBottom: "4px" }}>{q}</div>
            <div style={{ fontSize: "13px" }}>{places.filter((p) => p.quadrant === q).map((p) => p.nom).join(", ") || "—"}</div>
          </div>
        ))}
      </div>
      <div style={{ ...s.note, marginTop: "6px" }}>
        Influence en lignes (haute en haut), intérêt en colonnes (haut à gauche) ; « haut » = 4 ou 5. {partenaires.length - places.length} partenaire(s) sans notes ne sont pas placés.
      </div>
    </div>
  );
}

const NOUVEAU = { nom: "", sigle: "", categorie: "associatif", pays: "", bailleur: "" };

function NouveauPartenaire() {
  const navigate = useNavigate();
  const choix = useDonnees("partenariats/choix/");
  const [form, setForm] = useState(NOUVEAU);
  const [erreur, setErreur] = useState("");
  const creer = (e) => {
    e.preventDefault();
    api.post("partenariats/partenaires/", { ...form, bailleur: form.bailleur || null })
      .then((res) => navigate(`/partenariats/partenaires/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const bailleurs = (choix.data?.bailleurs || []).filter((b) => !b.partenaire);
  return (
    <Carte titre="Nouveau partenaire" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        <label>Nom<br /><input required value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} style={{ ...s.champ, minWidth: "240px" }} /></label>
        <label>Sigle<br /><input value={form.sigle} onChange={(e) => setForm({ ...form, sigle: e.target.value })} style={{ ...s.champ, width: "110px" }} /></label>
        <label>Catégorie<br /><Choix valeur={form.categorie} libelle="Catégorie du partenaire" options={Object.entries(CATEGORIES)} onChange={(categorie) => setForm({ ...form, categorie })} /></label>
        <label>Pays<br /><input value={form.pays} onChange={(e) => setForm({ ...form, pays: e.target.value })} style={s.champ} /></label>
        <label>Fiche bailleur liée<br /><Choix valeur={form.bailleur} vide="Aucune" libelle="Fiche bailleur liée" options={bailleurs.map((b) => [b.id, b.nom])} onChange={(bailleur) => setForm({ ...form, bailleur })} /></label>
        <button type="submit" style={s.btnPrimaire}>Créer</button>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>La fiche bailleur liée ouvre la vue à 360° sur les financements, propositions, opportunités et risques. Diligence et grille de capacités sont créées d'office.</div>
    </Carte>
  );
}

// ─── Conventions ──────────────────────────────────────────────────────────────

function Conventions({ role }) {
  const [statut, setStatut] = useState("");
  const ressource = useDonnees("partenariats/conventions/", statut ? { statut } : undefined);
  return (
    <div>
      {ROLES_SAISIE.includes(role) && <NouvelleConvention />}
      <Carte>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Statut<br />
          <Choix valeur={statut} vide="Tous" libelle="Statut des conventions" options={Object.entries(STATUTS)} onChange={setStatut} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(conventions) => (
              <Tableau vide="Aucune convention." colonnes={["Référence", "Partenaire", "Type", "Objet", "Montant (FCFA)", "Fin", "Statut", "Alertes"]}
                lignes={conventions.map((c) => [<Link key="r" to={`/partenariats/conventions/${c.id}`} style={s.lien}>{c.reference}</Link>,
                  c.partenaire_nom, c.type_libelle, c.objet, c.montant ? fcfa(c.montant) : "—", dateFr(c.date_fin),
                  <Pastille key="s" niveau={NIVEAU_STATUT[c.statut]}>{c.statut_libelle}</Pastille>, <Alertes key="a" liste={c.alertes} />])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

const NOUVELLE = { partenaire: "", type: "partenariat", objet: "", montant: "" };

function NouvelleConvention() {
  const navigate = useNavigate();
  const partenaires = useDonnees("partenariats/partenaires/");
  const [form, setForm] = useState(NOUVELLE);
  const [erreur, setErreur] = useState("");
  const creer = (e) => {
    e.preventDefault();
    api.post("partenariats/conventions/", { ...form, montant: form.montant || 0 })
      .then((res) => navigate(`/partenariats/conventions/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const options = (partenaires.data || []).filter((p) => p.etape !== "cloture").map((p) => [p.id, p.nom]);
  return (
    <Carte titre="Nouvelle convention" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        <label>Partenaire<br /><Choix valeur={form.partenaire} vide="Choisir…" libelle="Partenaire" options={options} onChange={(partenaire) => setForm({ ...form, partenaire })} /></label>
        <label>Type<br /><Choix valeur={form.type} libelle="Type de convention" options={Object.entries(TYPES_CONVENTION)} onChange={(type) => setForm({ ...form, type })} /></label>
        <label>Objet<br /><input required value={form.objet} onChange={(e) => setForm({ ...form, objet: e.target.value })} style={{ ...s.champ, minWidth: "260px" }} /></label>
        <label>Montant (FCFA)<br /><input type="number" min="0" value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "140px" }} /></label>
        <button type="submit" style={s.btnPrimaire}>Créer le brouillon</button>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>La convention se soumet une fois le partenaire arrivé à la formalisation (diligence et capacités faites).</div>
    </Carte>
  );
}

// ─── Échéances et visibilité ──────────────────────────────────────────────────

function Echeances() {
  const ressource = useDonnees("partenariats/echeances/");
  const [visibilite, setVisibilite] = useState(false);
  return (
    <Etat ressource={ressource}>
      {(e) => {
        const obligations = e.obligations.filter((o) => !visibilite || o.type === "visibilite");
        return (
          <div style={{ display: "grid", gap: "1rem" }}>
            <Carte titre={visibilite ? "Plan de communication partenaires" : "Obligations à rendre"}>
              <label style={{ fontSize: "13px", display: "inline-flex", gap: "6px", alignItems: "center", marginBottom: "10px" }}>
                <input type="checkbox" checked={visibilite} onChange={(ev) => setVisibilite(ev.target.checked)} /> Engagements de visibilité seulement
              </label>
              <Tableau vide="Rien à rendre." colonnes={["Échéance", "Partenaire", "Convention", "Obligation", "Type", "État"]}
                lignes={obligations.map((o) => [dateFr(o.echeance), <Link key="p" to={`/partenariats/partenaires/${o.partenaire_id}`} style={s.lien}>{o.partenaire}</Link>,
                  <Link key="c" to={`/partenariats/conventions/${o.convention}`} style={s.lien}>{o.convention_reference}</Link>, o.libelle, o.type_libelle,
                  o.alerte ? <Pastille key="a" niveau={o.alerte.niveau}>{o.alerte.niveau === "rouge" ? "En retard" : "Bientôt dû"}</Pastille> : <Pastille key="a">À venir</Pastille>])} />
            </Carte>
            <Carte titre="Tranches de sous-subvention à verser">
              <Tableau vide="Aucune tranche prévue." colonnes={["Prévue le", "Partenaire", "Convention", "Tranche", "Montant (FCFA)", "Condition", "État"]}
                lignes={e.tranches.map((t) => [dateFr(t.date_prevue), t.partenaire,
                  <Link key="c" to={`/partenariats/conventions/${t.convention}`} style={s.lien}>{t.convention_reference}</Link>, t.numero, fcfa(t.montant),
                  texte(t.condition_libelle),
                  <Pastille key="e" niveau={t.bloquee ? "orange" : t.condition_remplie ? "vert" : ""}>{t.bloquee ? "Bloquée" : t.condition_remplie ? "Versable" : "En attente du rapport"}</Pastille>])} />
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}

// ─── Réglages ─────────────────────────────────────────────────────────────────

const MODELE = { libelle: "", type: "partenariat", clauses: "" };

function Reglages({ role }) {
  const reglage = useDonnees("partenariats/reglage/");
  const modeles = useDonnees("partenariats/modeles/");
  const [modele, setModele] = useState(MODELE);
  const [erreur, setErreur] = useState("");
  const peutEcrire = role === "direction";
  const envoyer = (requete, ressource) => requete.then(() => { setErreur(""); ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
        <Carte titre="Circuit de signature">
          <Etat ressource={reglage}>
            {(r) => (
              <p style={{ fontSize: "14px" }}>Au-delà de{" "}
                <Saisie key={r.seuil_pca} type="number" valeur={r.seuil_pca} largeur={140} afficher={fcfa} peutEcrire={peutEcrire} libelle="Seuil de la deuxième signature"
                  onSauve={(v) => envoyer(api.put("partenariats/reglage/", { seuil_pca: v || 0 }), reglage)} /> FCFA, une deuxième personne de la Direction signe pour le PCA après la DE.</p>
            )}
          </Etat>
          <div style={{ ...s.note, marginTop: "8px" }}>Circuit : Responsable → visa du RAF → signature de la DE (→ PCA au-delà du seuil).</div>
        </Carte>
        <Carte titre="Modèles de convention">
          <Etat ressource={modeles}>
            {(liste) => (
              <Tableau vide="Aucun modèle." colonnes={["Modèle", "Type", "Clauses", ""]}
                lignes={liste.map((m) => [m.libelle, m.type_libelle, `${m.clauses.slice(0, 80)}${m.clauses.length > 80 ? "…" : ""}`,
                  peutEcrire ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`partenariats/modeles/${m.id}/`), modeles)}>Supprimer</button> : ""])} />
            )}
          </Etat>
          {peutEcrire && (
            <form style={{ display: "grid", gap: "8px", marginTop: "10px" }} onSubmit={(e) => {
              e.preventDefault();
              envoyer(api.post("partenariats/modeles/", modele), modeles).then((ok) => ok && setModele(MODELE));
            }}>
              <div style={formLigne}>
                <label>Libellé<br /><input required value={modele.libelle} onChange={(e) => setModele({ ...modele, libelle: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
                <label>Type<br /><Choix valeur={modele.type} libelle="Type du modèle" options={Object.entries(TYPES_CONVENTION)} onChange={(type) => setModele({ ...modele, type })} /></label>
              </div>
              <label>Clauses types<br /><textarea rows={5} value={modele.clauses} onChange={(e) => setModele({ ...modele, clauses: e.target.value })} style={{ ...s.champ, width: "100%" }} /></label>
              <div><button type="submit" style={s.btnSecondaire}>Ajouter le modèle</button></div>
            </form>
          )}
        </Carte>
      </div>
    </div>
  );
}
