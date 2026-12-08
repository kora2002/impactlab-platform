import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { corpsMultipart, MULTIPART } from "../ethique/outils";
import { ACCES, FORMATS, SECRETARIAT, SORTS, dateHeure, useEnvoi } from "./outils";

const NIVEAU_ACCES = { interne: "", restreint: "orange", confidentiel: "rouge" };
const Acces = ({ a }) => <Pastille niveau={NIVEAU_ACCES[a.acces]}>{a.acces_libelle}</Pastille>;

// ─── Onglet Archives (M19-03) : dépôt, recherche plein texte, plan de classement ─────────────────────────

export function Archives({ role, secretariat }) {
  const [filtres, setFiltres] = useState({ q: "", rubrique: "", echues: "" });
  const params = Object.fromEntries(Object.entries(filtres).filter(([, v]) => v));
  const archives = useDonnees("logistique/archives/", params);
  const rubriques = useDonnees("logistique/rubriques/");
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Deposer rubriques={rubriques.data || []} />
      <Carte titre="Rechercher dans les archives">
        <div style={formLigne}>
          <label>Mots cherchés<br /><input type="search" defaultValue={filtres.q} placeholder="Titre, mots-clés, contenu des fichiers texte et Word"
            style={{ ...s.champ, minWidth: "320px" }} onKeyDown={(e) => e.key === "Enter" && setFiltres({ ...filtres, q: e.target.value })}
            onBlur={(e) => setFiltres({ ...filtres, q: e.target.value })} /></label>
          <label>Rubrique<br /><Choix valeur={filtres.rubrique} vide="Toutes" libelle="Rubrique" options={(rubriques.data || []).map((r) => [r.id, `${r.code} ${r.intitule}`])}
            onChange={(rubrique) => setFiltres({ ...filtres, rubrique })} /></label>
          {role === "direction" && <label style={{ display: "inline-flex", gap: "6px", alignItems: "center" }}>
            <input type="checkbox" checked={Boolean(filtres.echues)} onChange={(e) => setFiltres({ ...filtres, echues: e.target.checked ? "1" : "" })} /> Conservation échue, à éliminer</label>}
        </div>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={archives}>
            {(liste) => (
              <Tableau vide="Aucun document ne correspond." colonnes={["Document", "Rubrique", "Date", "Émetteur", "Accès", "Version", "Conserver jusqu'au"]}
                lignes={liste.map((a) => [<Link key="t" to={`/logistique/archives/${a.id}`} style={s.lien}>{a.titre}</Link>, a.rubrique_libelle,
                  dateFr(a.date_document), texte(a.auteur), <Acces key="a" a={a} />, a.versions[0]?.numero ?? "—",
                  a.eliminable ? <Pastille key="c" niveau="orange">Échue le {dateFr(a.fin_conservation)}</Pastille> : dateFr(a.fin_conservation)])} />
            )}
          </Etat>
        </div>
        <div style={{ ...s.note, marginTop: "8px" }}>Chacun voit les documents de son niveau d'accès et ceux qu'il a déposés. Le contenu des PDF et des images n'est pas lu : décrivez-les par des mots-clés.</div>
      </Carte>
      <PlanClassement ressource={rubriques} secretariat={secretariat} />
    </div>
  );
}

const ARCHIVE = { rubrique: "", titre: "", reference: "", date_document: aujourdHui(), auteur: "", mots_cles: "", acces: "interne", description: "" };

function ChampsArchive({ form, setForm, rubriques }) {
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  return (
    <>
      <div style={formLigne}>
        <label>Rubrique<br /><Choix valeur={form.rubrique} vide="Choisir…" libelle="Rubrique du plan de classement" options={rubriques.map((r) => [r.id, `${r.code} ${r.intitule}`])} onChange={changer("rubrique")} /></label>
        <label>Titre<br /><input required maxLength={300} value={form.titre} onChange={changer("titre")} style={{ ...s.champ, minWidth: "260px" }} /></label>
        <label>Référence<br /><input maxLength={100} value={form.reference} onChange={changer("reference")} style={s.champ} /></label>
        <label>Date du document<br /><input type="date" required value={form.date_document} onChange={changer("date_document")} style={s.champ} /></label>
      </div>
      <div style={formLigne}>
        <label>Émetteur<br /><input maxLength={200} value={form.auteur} onChange={changer("auteur")} style={s.champ} placeholder="Service ou organisme" /></label>
        <label>Mots-clés<br /><input maxLength={300} value={form.mots_cles} onChange={changer("mots_cles")} style={{ ...s.champ, minWidth: "220px" }} /></label>
        <label>Accès<br /><Choix valeur={form.acces} libelle="Niveau d'accès" options={Object.entries(ACCES)} onChange={changer("acces")} /></label>
      </div>
      <label style={{ fontSize: "13px" }}>Description<br /><textarea rows={2} value={form.description} onChange={changer("description")} style={{ ...s.champ, width: "100%" }} /></label>
    </>
  );
}

function Deposer({ rubriques }) {
  const navigate = useNavigate();
  const [form, setForm] = useState(ARCHIVE);
  const [fichier, setFichier] = useState(null);
  const [erreur, envoyer] = useEnvoi();
  const deposer = (e) => {
    e.preventDefault();
    envoyer(api.post("logistique/archives/", corpsMultipart(form, fichier ? [fichier] : [], "fichier"), MULTIPART))
      .then((r) => r && navigate(`/logistique/archives/${r.data.id}`));
  };
  return (
    <Carte titre="Archiver un document">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={deposer} style={{ display: "grid", gap: "10px" }}>
        <ChampsArchive form={form} setForm={setForm} rubriques={rubriques} />
        <div style={formLigne}>
          <label>Fichier<br /><input type="file" required accept={FORMATS} onChange={(e) => setFichier(e.target.files[0] || null)} /></label>
          <button type="submit" style={s.btnPrimaire}>Archiver</button>
        </div>
      </form>
    </Carte>
  );
}

const RUBRIQUE = { code: "", intitule: "", duree: "10", sort_final: "detruire" };

function PlanClassement({ ressource, secretariat }) {
  const [form, setForm] = useState(RUBRIQUE);
  const [erreur, envoyer] = useEnvoi(ressource.recharger);
  return (
    <Carte titre="Plan de classement et durées de conservation">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(liste) => (
          <Tableau vide="Aucune rubrique : le secrétariat crée d'abord le plan de classement." colonnes={["Code", "Rubrique", "Conservation (ans)", "Sort final", ""]}
            lignes={liste.map((r) => [r.code, r.intitule,
              <Saisie key={`d${r.id}${r.duree}`} valeur={r.duree} largeur={70} peutEcrire={secretariat} libelle={`Durée de conservation de ${r.intitule}`}
                onSauve={(duree) => envoyer(api.patch(`logistique/rubriques/${r.id}/`, { duree }))} />,
              <Choix key="s" valeur={r.sort_final} peutEcrire={secretariat} libelle={`Sort final de ${r.intitule}`} options={Object.entries(SORTS)}
                onChange={(sort_final) => envoyer(api.patch(`logistique/rubriques/${r.id}/`, { sort_final }))} />,
              secretariat ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`logistique/rubriques/${r.id}/`))}>Supprimer</button> : ""])} />
        )}
      </Etat>
      {secretariat && (
        <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("logistique/rubriques/", form)).then((r) => r && setForm(RUBRIQUE)); }}>
          <label>Code<br /><input required maxLength={20} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} style={{ ...s.champ, width: "90px" }} placeholder="2.1" /></label>
          <label>Rubrique<br /><input required maxLength={200} value={form.intitule} onChange={(e) => setForm({ ...form, intitule: e.target.value })} style={{ ...s.champ, minWidth: "240px" }} /></label>
          <label>Conservation (ans)<br /><input type="number" min="0" max="200" required value={form.duree} onChange={(e) => setForm({ ...form, duree: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
          <label>Sort final<br /><Choix valeur={form.sort_final} libelle="Sort final" options={Object.entries(SORTS)} onChange={(sort_final) => setForm({ ...form, sort_final })} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter la rubrique</button>
        </form>
      )}
      <div style={{ ...s.note, marginTop: "8px" }}>La durée court à partir de la date du document. À son terme, la Direction élimine les documents dont la rubrique prévoit la destruction.</div>
    </Carte>
  );
}

// ─── Fiche d'un document archivé ──────────────────────────────────────────────

export default function FicheArchive() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { utilisateur } = useAuth();
  const archive = useDonnees(`logistique/archives/${id}/`);
  const rubriques = useDonnees("logistique/rubriques/");
  const [erreur, envoyer] = useEnvoi(archive.recharger);
  const [edition, setEdition] = useState(null);
  const [version, setVersion] = useState({ fichier: null, commentaire: "" });
  const role = utilisateur?.role;

  const enregistrer = (e) => {
    e.preventDefault();
    envoyer(api.patch(`logistique/archives/${id}/`, edition)).then((r) => r && setEdition(null));
  };
  const versionner = (e) => {
    e.preventDefault();
    const formulaire = e.target;
    envoyer(api.post(`logistique/archives/${id}/versions/`, corpsMultipart({ commentaire: version.commentaire }, version.fichier ? [version.fichier] : [], "fichier"), MULTIPART))
      .then((r) => { if (r) { setVersion({ fichier: null, commentaire: "" }); formulaire.reset(); } });
  };
  const eliminer = () => window.confirm("Éliminer définitivement ce document et toutes ses versions ?")
    && envoyer(api.delete(`logistique/archives/${id}/`)).then((r) => r && navigate("/logistique?onglet=archives"));

  return (
    <div>
      <p style={s.note}><Link to="/logistique?onglet=archives" style={s.lien}>Archives</Link></p>
      <Etat ressource={archive}>
        {(a) => {
          const peutModifier = SECRETARIAT.includes(role) || a.depose_par === utilisateur?.id;
          return (
            <>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{a.titre} <Acces a={a} /></h1>
                  <p style={s.sousTitre}>{a.rubrique_libelle}{a.reference ? ` · ${a.reference}` : ""} · du {dateFr(a.date_document)}</p>
                </div>
              </div>
              {erreur && <div style={s.erreur}>{erreur}</div>}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
                <Carte titre="Métadonnées">
                  {edition ? (
                    <form onSubmit={enregistrer} style={{ display: "grid", gap: "10px" }}>
                      <ChampsArchive form={edition} setForm={setEdition} rubriques={rubriques.data || []} />
                      <div style={{ display: "flex", gap: "8px" }}>
                        <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
                        <button type="button" style={s.btnSecondaire} onClick={() => setEdition(null)}>Annuler</button>
                      </div>
                    </form>
                  ) : (
                    <>
                      <Ligne libelle="Émetteur">{texte(a.auteur)}</Ligne>
                      <Ligne libelle="Mots-clés">{texte(a.mots_cles)}</Ligne>
                      <Ligne libelle="Description">{texte(a.description)}</Ligne>
                      <Ligne libelle="Accès">{a.acces_libelle}</Ligne>
                      <Ligne libelle="Déposé par">{texte(a.depose_par_nom)} le {dateFr(a.cree_le)}</Ligne>
                      {peutModifier && <button type="button" style={{ ...s.btnSecondaire, marginTop: "10px" }}
                        onClick={() => setEdition(Object.fromEntries(Object.keys(ARCHIVE).map((cle) => [cle, a[cle] ?? ""])))}>Modifier</button>}
                    </>
                  )}
                </Carte>
                <Carte titre="Conservation">
                  <Ligne libelle="Conserver jusqu'au">{dateFr(a.fin_conservation)}</Ligne>
                  <Ligne libelle="Sort final">{a.sort_final_libelle}</Ligne>
                  {a.eliminable && <div style={{ ...s.avertissement, marginTop: "10px" }}>La durée de conservation est écoulée : le document peut être éliminé.</div>}
                  {a.eliminable && role === "direction" && <button type="button" style={s.btnSecondaire} onClick={eliminer}>Éliminer définitivement</button>}
                </Carte>
              </div>
              <Carte titre="Versions" style={{ marginTop: "1rem" }}>
                <Tableau vide="Aucune version." colonnes={["Version", "Déposée le", "Par", "Commentaire", ""]}
                  lignes={a.versions.map((v) => [v.numero, dateHeure(v.date), texte(v.deposee_par_nom), texte(v.commentaire),
                    <button key="t" type="button" style={btnLigne} onClick={() => telecharger(`logistique/versions/${v.id}/fichier/`, v.nom_fichier)}>Télécharger</button>])} />
                {peutModifier && (
                  <form onSubmit={versionner} style={{ ...formLigne, marginTop: "10px" }}>
                    <label>Nouvelle version<br /><input type="file" required accept={FORMATS} onChange={(e) => setVersion({ ...version, fichier: e.target.files[0] || null })} /></label>
                    <label>Commentaire<br /><input maxLength={300} value={version.commentaire} onChange={(e) => setVersion({ ...version, commentaire: e.target.value })} style={{ ...s.champ, minWidth: "240px" }} /></label>
                    <button type="submit" style={s.btnSecondaire}>Déposer</button>
                  </form>
                )}
              </Carte>
            </>
          );
        }}
      </Etat>
    </div>
  );
}
