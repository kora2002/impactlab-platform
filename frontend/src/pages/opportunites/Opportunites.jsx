import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Depot, Fichier } from "../consultants/ui";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { NIVEAU_STATUT, ROLES_PIECES, ROLES_SAISIE, STATUTS, TYPES, TYPES_PIECE, TYPES_SOURCE } from "./outils";
import { Alertes } from "./ui";

const ONGLETS = [
  { id: "opportunites", libelle: "Opportunités", Contenu: Liste },
  { id: "pipeline", libelle: "Pipeline", Contenu: Pipeline },
  { id: "pieces", libelle: "Pièces administratives", Contenu: Pieces },
  { id: "reglages", libelle: "Réglages", Contenu: Reglages },
];

// Veille et suivi des appels d'offres et appels à projets (IMPACT'LAB 360, module M30). L'onglet vit dans l'adresse.
export default function Opportunites() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Appels et opportunités</h1>
          <p style={s.sousTitre}>Veille, décision Go / No-Go, préparation de la réponse et résultat, jusqu'au pipeline de mobilisation des ressources</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques de la veille" />
      </div>
      <Contenu role={role} />
    </div>
  );
}

// ─── Opportunités ─────────────────────────────────────────────────────────────

function Liste({ role }) {
  const [statut, setStatut] = useState("");
  const ressource = useDonnees("opportunites/opportunites/", statut ? { statut } : undefined);
  return (
    <div>
      {ROLES_SAISIE.includes(role) && <Nouvelle />}
      <Carte>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Statut<br />
          <Choix valeur={statut} vide="Tous" libelle="Statut des opportunités" options={Object.entries(STATUTS)} onChange={setStatut} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(opportunites) => (
              <Tableau vide="Aucune opportunité." colonnes={["Référence", "Objet", "Bailleur", "Type", "Dépôt", "Montant (FCFA)", "Score", "Statut", "Alertes"]}
                lignes={opportunites.map((o) => [<Link key="r" to={`/opportunites/${o.id}`} style={s.lien}>{o.reference}</Link>, o.intitule, o.bailleur_nom,
                  o.type_libelle, dateFr(o.date_limite), o.sollicite ? fcfa(o.sollicite) : "—", o.score === null ? "—" : `${o.score} %`,
                  <Pastille key="s" niveau={NIVEAU_STATUT[o.statut]}>{o.statut_libelle}</Pastille>, <Alertes key="a" liste={o.alertes} />])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

const NOUVELLE = { intitule: "", type: "appel_projets", bailleur: "", source: "", reference_appel: "", date_limite: "", montant: "", theme: "", pays: "" };

function Nouvelle() {
  const navigate = useNavigate();
  const choix = useDonnees("opportunites/choix/");
  const [form, setForm] = useState(NOUVELLE);
  const [erreur, setErreur] = useState("");
  const champ = (nom, libelle, props = {}) => (
    <label>{libelle}<br /><input value={form[nom]} onChange={(e) => setForm({ ...form, [nom]: e.target.value })} style={s.champ} {...props} /></label>
  );
  const creer = (e) => {
    e.preventDefault();
    api.post("opportunites/opportunites/", { ...form, source: form.source || null, montant: form.montant || null })
      .then((res) => navigate(`/opportunites/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const c = choix.data || { bailleurs: [], sources: [] };
  return (
    <Carte titre="Nouvelle opportunité" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        {champ("intitule", "Objet de l'appel", { required: true, style: { ...s.champ, minWidth: "260px" } })}
        <label>Type<br /><Choix valeur={form.type} libelle="Type" options={Object.entries(TYPES)} onChange={(type) => setForm({ ...form, type })} /></label>
        <label>Bailleur<br /><Choix valeur={form.bailleur} vide="Choisir…" libelle="Bailleur" options={c.bailleurs.map((b) => [b.id, b.nom])} onChange={(bailleur) => setForm({ ...form, bailleur })} /></label>
        <label>Source<br /><Choix valeur={form.source} vide="Aucune" libelle="Source" options={c.sources.map((x) => [x.id, x.nom])} onChange={(source) => setForm({ ...form, source })} /></label>
        {champ("reference_appel", "Référence de l'appel")}
        {champ("date_limite", "Date limite de dépôt", { type: "date", required: true })}
        {champ("montant", "Montant ou plafond (FCFA)", { type: "number", min: "0", style: { ...s.champ, width: "140px" } })}
        {champ("theme", "Thème")}
        {champ("pays", "Pays")}
        <button type="submit" style={s.btnPrimaire}>Créer</button>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>L'axe du plan stratégique est proposé d'après l'objet et le thème ; la grille Go / No-Go est copiée des réglages.</div>
    </Carte>
  );
}

// ─── Pipeline ─────────────────────────────────────────────────────────────────

function Pipeline() {
  const [annee, setAnnee] = useState(new Date().getFullYear());
  const ressource = useDonnees("opportunites/pipeline/", { annee });
  const taux = (t) => (t === null ? "—" : `${t} %`);
  const parCle = (titre, lignes) => (
    <Carte titre={titre}>
      <Tableau vide="Aucun résultat connu." colonnes={["", "Retenues", "Rejetées", "Taux de succès", "Obtenu (FCFA)"]}
        lignes={lignes.map((l) => [l.cle, l.retenues, l.rejetees, taux(l.taux), fcfa(l.obtenu)])} />
    </Carte>
  );
  return (
    <div>
      <label style={{ fontSize: "13px", color: "#71717A" }}>Année de dépôt<br />
        <input type="number" value={annee} onChange={(e) => setAnnee(e.target.value)} aria-label="Année de dépôt" style={{ ...s.champ, width: "100px" }} />
      </label>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(p) => (
            <div>
              <div style={grilleChiffres}>
                <Chiffre libelle="Sollicité" note={`${p.nombre} opportunité(s) dans l'année`}>{fcfa(p.sollicite)} FCFA</Chiffre>
                <Chiffre libelle="En attente (Go et soumises)">{fcfa(p.en_attente)} FCFA</Chiffre>
                <Chiffre libelle="En attente pondéré" note="par la probabilité de succès">{fcfa(p.pondere)} FCFA</Chiffre>
                <Chiffre libelle="Obtenu">{fcfa(p.obtenu)} FCFA</Chiffre>
                <Chiffre libelle="Taux de succès" note="retenues sur décidées">{taux(p.taux_succes)}</Chiffre>
              </div>
              <Carte titre="Face au besoin à mobiliser" style={{ marginBottom: "1rem" }}>
                {p.besoin ? (
                  <Tableau colonnes={["Référence", "Besoin à mobiliser", "Obtenu", "Reste à mobiliser", "Reste après le pondéré"]}
                    lignes={[["mab", `MAB ${p.annee} · ${p.besoin.plan}`], ["ptba", `PTBA ${p.annee}`]].filter(([cle]) => p.besoin[cle] !== null)
                      .map(([cle, libelle]) => [libelle, fcfa(p.besoin[cle]), fcfa(p.obtenu), fcfa(p.besoin[cle] - p.obtenu), fcfa(p.besoin[cle] - p.obtenu - p.pondere)])} />
                ) : <p style={s.note}>Aucun plan stratégique : pas de besoin à comparer.</p>}
              </Carte>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem" }}>
                {parCle("Par bailleur", p.par_bailleur)}
                {parCle("Par thème", p.par_theme)}
                {parCle("Par type d'appel", p.par_type)}
                <Carte titre="Par statut">
                  <Tableau colonnes={["Statut", "Nombre"]} lignes={Object.entries(STATUTS).map(([code, libelle]) => [libelle, p.par_statut[code] || 0])} />
                </Carte>
              </div>
            </div>
          )}
        </Etat>
      </div>
    </div>
  );
}

// ─── Pièces administratives ───────────────────────────────────────────────────

const PIECE = { type: "attestation_fiscale", libelle: "", date_emission: "", date_validite: "" };

function Pieces({ role }) {
  const ressource = useDonnees("opportunites/pieces/");
  const [form, setForm] = useState(PIECE);
  const [fichier, setFichier] = useState(null);
  const [erreur, setErreur] = useState("");
  const peutEcrire = ROLES_PIECES.includes(role);
  const envoyer = (requete) => requete.then(() => { setErreur(""); ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  const creer = (e) => {
    e.preventDefault();
    const donnees = new FormData();
    Object.entries(form).forEach(([cle, valeur]) => valeur && donnees.append(cle, valeur));
    if (fichier) donnees.append("fichier", fichier);
    envoyer(api.post("opportunites/pieces/", donnees)).then((ok) => ok && (setForm(PIECE), setFichier(null), e.target.reset()));
  };
  const deposer = (piece, f) => {
    const donnees = new FormData();
    donnees.append("fichier", f);
    envoyer(api.patch(`opportunites/pieces/${piece.id}/`, donnees));
  };
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {peutEcrire && (
        <Carte titre="Nouvelle pièce" style={{ marginBottom: "1rem" }}>
          <form onSubmit={creer} style={formLigne}>
            <label>Type<br /><Choix valeur={form.type} libelle="Type de pièce" options={Object.entries(TYPES_PIECE)} onChange={(type) => setForm({ ...form, type })} /></label>
            <label>Libellé<br /><input required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <label>Émise le<br /><input type="date" value={form.date_emission} onChange={(e) => setForm({ ...form, date_emission: e.target.value })} style={s.champ} /></label>
            <label>Valable jusqu'au<br /><input type="date" value={form.date_validite} onChange={(e) => setForm({ ...form, date_validite: e.target.value })} style={s.champ} /></label>
            <label>Fichier<br /><Depot libelle="Fichier de la pièce" onFichier={setFichier} /></label>
            <button type="submit" style={s.btnPrimaire}>Ajouter</button>
          </form>
        </Carte>
      )}
      <Carte>
        <Etat ressource={ressource}>
          {(pieces) => (
            <Tableau vide="Aucune pièce enregistrée." colonnes={["Pièce", "Type", "Émise le", "Valable jusqu'au", "État", "Fichier", ""]}
              lignes={pieces.map((p) => [p.libelle, p.type_libelle, dateFr(p.date_emission),
                <Saisie key={`v${p.id}${p.date_validite}`} type="date" valeur={p.date_validite} largeur={150} afficher={dateFr} peutEcrire={peutEcrire}
                  libelle={`Validité de ${p.libelle}`} onSauve={(v) => envoyer(api.patch(`opportunites/pieces/${p.id}/`, { date_validite: v || null }))} />,
                p.alerte ? <Pastille key="e" niveau={p.alerte.niveau}>{p.alerte.texte}</Pastille> : <Pastille key="e" niveau={p.date_validite ? "vert" : ""}>{p.date_validite ? "Valide" : "Sans échéance"}</Pastille>,
                <span key="f" style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}><Fichier url={p.fichier} />{peutEcrire && <Depot libelle={`Remplacer le fichier de ${p.libelle}`} onFichier={(f) => deposer(p, f)} />}</span>,
                peutEcrire ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`opportunites/pieces/${p.id}/`))}>Supprimer</button> : ""])} />
          )}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>Une pièce passe en orange 30 jours avant son expiration, en rouge une fois expirée.</div>
      </Carte>
    </div>
  );
}

// ─── Réglages ─────────────────────────────────────────────────────────────────

function Reglages({ role }) {
  const reglage = useDonnees("opportunites/reglage/");
  const criteres = useDonnees("opportunites/criteres/");
  const sources = useDonnees("opportunites/sources/");
  const choix = useDonnees("opportunites/choix/");
  const [critere, setCritere] = useState({ libelle: "", poids: "1" });
  const [source, setSource] = useState({ nom: "", type: "portail", lien: "", bailleur: "" });
  const [erreur, setErreur] = useState("");
  const peutEcrire = role === "direction";
  const envoyer = (requete, ressource) => requete.then(() => { setErreur(""); ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
        <Carte titre="Grille Go / No-Go">
          <Etat ressource={reglage}>
            {(r) => (
              <p style={{ fontSize: "14px", marginBottom: "10px" }}>Un Go est conseillé à partir de{" "}
                <Saisie key={r.seuil_go} type="number" valeur={r.seuil_go} largeur={80} peutEcrire={peutEcrire} libelle="Seuil conseillé pour un Go"
                  onSauve={(v) => envoyer(api.put("opportunites/reglage/", { seuil_go: v || 0 }), reglage)} /> % ; la DE décide.</p>
            )}
          </Etat>
          <Etat ressource={criteres}>
            {(liste) => (
              <Tableau colonnes={["Critère", "Poids", "Actif", ""]}
                lignes={liste.map((c) => [
                  <Saisie key={`l${c.id}${c.libelle}`} type="text" valeur={c.libelle} largeur={220} peutEcrire={peutEcrire} libelle="Libellé du critère"
                    onSauve={(v) => envoyer(api.patch(`opportunites/criteres/${c.id}/`, { libelle: v }), criteres)} />,
                  <Saisie key={`p${c.id}${c.poids}`} type="number" valeur={c.poids} largeur={70} peutEcrire={peutEcrire} libelle={`Poids de ${c.libelle}`}
                    onSauve={(v) => envoyer(api.patch(`opportunites/criteres/${c.id}/`, { poids: v || 1 }), criteres)} />,
                  <input key="a" type="checkbox" checked={c.actif} disabled={!peutEcrire} aria-label={`${c.libelle} actif`}
                    onChange={(e) => envoyer(api.patch(`opportunites/criteres/${c.id}/`, { actif: e.target.checked }), criteres)} />,
                  peutEcrire ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`opportunites/criteres/${c.id}/`), criteres)}>Supprimer</button> : ""])} />
            )}
          </Etat>
          {peutEcrire && (
            <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => {
              e.preventDefault();
              envoyer(api.post("opportunites/criteres/", { ...critere, ordre: (criteres.data?.length || 0) + 1 }), criteres).then((ok) => ok && setCritere({ libelle: "", poids: "1" }));
            }}>
              <label>Nouveau critère<br /><input required value={critere.libelle} onChange={(e) => setCritere({ ...critere, libelle: e.target.value })} style={s.champ} /></label>
              <label>Poids<br /><input type="number" min="1" value={critere.poids} onChange={(e) => setCritere({ ...critere, poids: e.target.value })} style={{ ...s.champ, width: "70px" }} /></label>
              <button type="submit" style={s.btnSecondaire}>Ajouter</button>
            </form>
          )}
          <div style={{ ...s.note, marginTop: "8px" }}>Les changements valent pour les opportunités créées ensuite : chacune garde la grille de sa création.</div>
        </Carte>
        <Carte titre="Sources de veille">
          <Etat ressource={sources}>
            {(liste) => (
              <Tableau vide="Aucune source." colonnes={["Source", "Type", "Bailleur", "Lien", ""]}
                lignes={liste.map((x) => [x.nom, x.type_libelle, texte(x.bailleur_nom), <Fichier key="l" url={x.lien} libelle="Ouvrir" />,
                  peutEcrire ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`opportunites/sources/${x.id}/`), sources)}>Supprimer</button> : ""])} />
            )}
          </Etat>
          {peutEcrire && (
            <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => {
              e.preventDefault();
              envoyer(api.post("opportunites/sources/", { ...source, bailleur: source.bailleur || null }), sources).then((ok) => ok && setSource({ nom: "", type: "portail", lien: "", bailleur: "" }));
            }}>
              <label>Nom<br /><input required value={source.nom} onChange={(e) => setSource({ ...source, nom: e.target.value })} style={s.champ} /></label>
              <label>Type<br /><Choix valeur={source.type} libelle="Type de source" options={Object.entries(TYPES_SOURCE)} onChange={(type) => setSource({ ...source, type })} /></label>
              <label>Bailleur<br /><Choix valeur={source.bailleur} vide="Aucun" libelle="Bailleur de la source" options={(choix.data?.bailleurs || []).map((b) => [b.id, b.nom])}
                onChange={(bailleur) => setSource({ ...source, bailleur })} /></label>
              <label>Lien<br /><input type="url" value={source.lien} onChange={(e) => setSource({ ...source, lien: e.target.value })} style={s.champ} /></label>
              <button type="submit" style={s.btnSecondaire}>Ajouter</button>
            </form>
          )}
        </Carte>
      </div>
    </div>
  );
}
