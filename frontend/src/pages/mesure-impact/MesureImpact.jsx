import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { ETATS, GROUPES, ROLES_REGLAGE, ROLES_SAISIE, ROLES_VALEURS, VAGUES, ratio } from "./outils";
import { EtatEnquete, SaisieEnquete } from "./ui";

const ONGLETS = [
  { id: "projets", libelle: "Projets", Contenu: Projets },
  { id: "enquetes", libelle: "Enquêtes", Contenu: Enquetes },
  { id: "valeurs", libelle: "Valeurs de référence", Contenu: Valeurs },
  { id: "reglages", libelle: "Réglages", Contenu: Reglages },
];

// Mesure d'impact à 1, 2 et 3 ans et retour sur investissement (IMPACT'LAB 360, module M26). L'onglet vit dans l'adresse.
export default function MesureImpact() {
  const [params, setParams] = useSearchParams();
  const role = useAuth().utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Impact et ROI</h1>
          <p style={s.sousTitre}>Suivi des bénéficiaires à 12, 24 et 36 mois, coût complet, retour social sur investissement et comparaison des projets</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques de la mesure d'impact" />
      </div>
      <Contenu role={role} />
    </div>
  );
}

// ─── Projets ──────────────────────────────────────────────────────────────────

function Projets() {
  const navigate = useNavigate();
  const ressource = useDonnees("mesure-impact/projets/");
  const annee = new Date().getFullYear();
  return (
    <Etat ressource={ressource}>
      {(d) => (
        <div style={{ display: "grid", gap: "1rem" }}>
          <Carte>
            <div style={{ ...formLigne, justifyContent: "space-between" }}>
              <label>Ouvrir un projet<br />
                <Choix valeur="" vide="Choisir un projet…" libelle="Projet à ouvrir" options={d.tous.map((p) => [p.id, `${p.code} — ${p.intitule}`])}
                  onChange={(id) => id && navigate(`/mesure-impact/projets/${id}`)} />
              </label>
              <Link to={`/mesure-impact/rapport/${annee}`} style={s.lien}>Rapport d'impact {annee} →</Link>
            </div>
          </Carte>
          <Carte titre="Comparaison des projets">
            <Tableau vide="Aucun projet n'a encore de suivi ni de carte d'impact."
              colonnes={["Projet", "Programme", "Coût complet (FCFA)", "Bénéficiaires suivis", "Coût par bénéficiaire", "Coût par emploi créé", "Emplois par million", "Valeur créée (FCFA)", "SROI"]}
              lignes={d.projets.map((p) => [<Link key="p" to={`/mesure-impact/projets/${p.projet}`} style={s.lien}>{p.code}</Link>, p.programme,
                fcfa(p.cout), p.beneficiaires, fcfa(p.par_beneficiaire), fcfa(p.par_emploi_cree), ratio(p.emplois_par_million), fcfa(p.va), ratio(p.sroi)])} />
            <div style={{ ...s.note, marginTop: "8px" }}>Scénario central. Valeur créée : valeur actuelle des bénéfices monétisés, après ajustements.</div>
          </Carte>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
            <Regroupement titre="Par programme" lignes={d.programmes} />
            <Regroupement titre="Par axe stratégique" lignes={d.axes} note="Un projet rattaché à plusieurs axes compte dans chacun." />
          </div>
        </div>
      )}
    </Etat>
  );
}

function Regroupement({ titre, lignes, note }) {
  return (
    <Carte titre={titre}>
      <Tableau vide="—" colonnes={["", "Projets", "Coût complet (FCFA)", "Valeur créée (FCFA)", "SROI"]}
        lignes={lignes.map((g) => [g.nom, g.projets, fcfa(g.cout), fcfa(g.va), ratio(g.sroi)])} />
      {note && <div style={{ ...s.note, marginTop: "8px" }}>{note}</div>}
    </Carte>
  );
}

// ─── Enquêtes ─────────────────────────────────────────────────────────────────

function Enquetes({ role }) {
  const [etat, setEtat] = useState("a_relancer");
  const [ouverte, setOuverte] = useState(null);
  const [erreur, setErreur] = useState("");
  const ressource = useDonnees("mesure-impact/enquetes/", etat ? { etat } : undefined);
  const peutEcrire = ROLES_SAISIE.includes(role);
  const relancer = (e) => api.post(`mesure-impact/enquetes/${e.id}/relancer/`).then(() => { setErreur(""); ressource.recharger(); })
    .catch((err) => setErreur(messageErreur(err)));
  return (
    <Carte>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <label style={{ fontSize: "13px", color: "#71717A" }}>État<br />
        <Choix valeur={etat} vide="Toutes" libelle="État des enquêtes" options={Object.entries(ETATS).map(([k, [l]]) => [k, l])} onChange={setEtat} />
      </label>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(enquetes) => (
            <Tableau vide="Aucune enquête." colonnes={["Prévue le", "Bénéficiaire", "Téléphone", "Projet", "Vague", "Groupe", "Relances", "État", ""]}
              lignes={enquetes.map((e) => [dateFr(e.date_prevue), e.nom, e.telephone,
                <Link key="p" to={`/mesure-impact/projets/${e.projet}`} style={s.lien}>{e.projet_code}</Link>, VAGUES[e.vague], GROUPES[e.groupe],
                e.relances ? `${e.relances} (dernière le ${dateFr(e.derniere_relance)})` : "0", <EtatEnquete key="e" etat={e.etat} />,
                peutEcrire ? (
                  <span key="a">
                    {e.statut === "a_faire" && <button type="button" style={btnLigne} onClick={() => relancer(e)}>Relancer</button>}
                    <button type="button" style={btnLigne} onClick={() => setOuverte(e)}>Saisir</button>
                  </span>
                ) : ""])} />
          )}
        </Etat>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>Une relance se compte ici après l'appel ou le message ; l'envoi par SMS ou WhatsApp n'est pas encore branché.</div>
      {ouverte && <SaisieEnquete enquete={ouverte} nom={ouverte.nom} onFermer={() => setOuverte(null)} onEnregistre={ressource.recharger} />}
    </Carte>
  );
}

// ─── Valeurs de référence ─────────────────────────────────────────────────────

const VALEUR = { libelle: "", unite: "", valeur: "", source: "", date_source: "" };

function Valeurs({ role }) {
  const ressource = useDonnees("mesure-impact/valeurs/");
  const [form, setForm] = useState(VALEUR);
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then(() => { setErreur(""); ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  const champ = (cle, props = {}) => <input required value={form[cle]} onChange={(e) => setForm({ ...form, [cle]: e.target.value })} style={s.champ} {...props} />;
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {ROLES_VALEURS.includes(role) && (
        <Carte titre="Proposer une valeur">
          <form style={formLigne} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("mesure-impact/valeurs/", form)).then((ok) => ok && setForm(VALEUR)); }}>
            <label>Libellé<br />{champ("libelle", { style: { ...s.champ, minWidth: "200px" } })}</label>
            <label>Unité<br />{champ("unite", { placeholder: "par emploi créé et par an" })}</label>
            <label>Valeur (FCFA)<br />{champ("valeur", { type: "number", min: "0", style: { ...s.champ, width: "140px" } })}</label>
            <label>Source<br />{champ("source", { style: { ...s.champ, minWidth: "220px" } })}</label>
            <label>Date de la source<br />{champ("date_source", { type: "date" })}</label>
            <button type="submit" style={s.btnPrimaire}>Proposer</button>
          </form>
        </Carte>
      )}
      <Carte titre="Bibliothèque">
        <Etat ressource={ressource}>
          {(valeurs) => (
            <Tableau vide="Aucune valeur de référence." colonnes={["Libellé", "Unité", "Valeur (FCFA)", "Source", "Date de la source", "Statut", ""]}
              lignes={valeurs.map((v) => [v.libelle, v.unite, fcfa(v.valeur), v.source, dateFr(v.date_source),
                v.validee ? <Pastille key="s" niveau="vert">Validée le {dateFr(v.date_validation)}</Pastille> : <Pastille key="s" niveau="orange">Proposée</Pastille>,
                <span key="a">
                  {role === "direction" && !v.validee && <button type="button" style={btnLigne} onClick={() => envoyer(api.post(`mesure-impact/valeurs/${v.id}/valider/`))}>Valider</button>}
                  {ROLES_VALEURS.includes(role) && !v.utilisee && <button type="button" style={btnLigne} onClick={() => envoyer(api.delete(`mesure-impact/valeurs/${v.id}/`))}>Supprimer</button>}
                </span>])} />
          )}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>Seule une valeur validée par la Direction entre dans une carte d'impact. Changer son montant, son unité ou sa source la repasse en « proposée ».</div>
      </Carte>
    </div>
  );
}

// ─── Réglages ─────────────────────────────────────────────────────────────────

function Reglages({ role }) {
  const reglage = useDonnees("mesure-impact/reglage/");
  const [erreur, setErreur] = useState("");
  const peutEcrire = ROLES_REGLAGE.includes(role);
  const sauver = (cle) => (v) => api.put("mesure-impact/reglage/", { [cle]: v || 0 }).then(() => { setErreur(""); reglage.recharger(); })
    .catch((err) => setErreur(messageErreur(err)));
  return (
    <Carte titre="Calcul du coût complet et des scénarios">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={reglage}>
        {(r) => (
          <div style={{ display: "grid", gap: "8px", fontSize: "14px" }}>
            <p>Frais de structure :{" "}
              <Saisie key={`s${r.taux_structure}`} valeur={r.taux_structure} largeur={80} peutEcrire={peutEcrire} libelle="Taux de frais de structure" onSauve={sauver("taux_structure")} /> % des coûts directs du projet.</p>
            <p>Scénarios bas et haut : valeur créée ∓{" "}
              <Saisie key={`e${r.ecart_scenarios}`} valeur={r.ecart_scenarios} largeur={80} peutEcrire={peutEcrire} libelle="Écart des scénarios" onSauve={sauver("ecart_scenarios")} /> %.</p>
          </div>
        )}
      </Etat>
      <div style={{ ...s.note, marginTop: "8px" }}>Valeurs retenues faute de chiffre dans le cahier des charges (10 % et 20 %), à confirmer par la Direction et le RAF.</div>
    </Carte>
  );
}
