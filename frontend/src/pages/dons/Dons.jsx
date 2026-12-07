import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { CANAUX, FORMES, MODES, STATUTS, TEINTE_STATUT, TYPES, TYPES_NATURE, nature, nomComplet } from "./outils";

const ONGLETS = [
  { id: "dons", libelle: "Dons", Contenu: Registre },
  { id: "donateurs", libelle: "Donateurs", Contenu: Donateurs },
  { id: "controle", libelle: "Contrôle éthique", Contenu: Controle },
  { id: "fonds", libelle: "Fonds affectés", Contenu: FondsAffectes },
];
const lienDon = (d) => <Link key="n" to={`/dons/${d.id}`} style={s.lien}>{d.numero}</Link>;
const lienDonateur = (id, nom) => <Link key="d" to={`/dons/donateurs/${id}`} style={s.lien}>{nom}</Link>;

// Dons, donateurs et collecte (IMPACT'LAB 360, module M13). L'onglet vit dans l'adresse.
export default function Dons() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Dons et donateurs</h1>
          <p style={s.sousTitre}>Registre des dons financiers et en nature, contrôle éthique, reçus et attestations</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des dons" />
      </div>
      <Contenu estDirection={utilisateur?.role === "direction"} />
    </div>
  );
}

const annees = () => [0, 1, 2, 3].map((e) => { const a = new Date().getFullYear() - e; return [a, String(a)]; });

function Registre() {
  const [annee, setAnnee] = useState(new Date().getFullYear());
  const [statut, setStatut] = useState("");
  const synthese = useDonnees("dons/synthese/", { annee });
  const ressource = useDonnees("dons/dons/", statut ? { annee, statut } : { annee });
  const [erreur, setErreur] = useState("");
  const exporter = () => telecharger(`dons/registre/?annee=${annee}`, `Registre_des_dons_${annee}.xlsx`).catch((err) => setErreur(messageErreur(err)));
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <NouveauDon recharger={() => { ressource.recharger(); synthese.recharger(); }} />
      <Etat ressource={synthese}>
        {(t) => (
          <div style={grilleChiffres}>
            <Chiffre libelle={`Dons financiers validés ${annee}`}>{fcfa(t.financier)} FCFA</Chiffre>
            <Chiffre libelle={`Dons en nature validés ${annee}`}>{fcfa(t.nature)} FCFA</Chiffre>
            <Chiffre libelle="Donateurs">{t.donateurs}</Chiffre>
            <Chiffre libelle="À vérifier">{t.a_verifier}</Chiffre>
          </div>
        )}
      </Etat>
      <Carte>
        <div style={{ ...formLigne, marginBottom: "12px" }}>
          <label>Année<br /><Choix valeur={annee} libelle="Année" options={annees()} onChange={(a) => setAnnee(Number(a))} /></label>
          <label>Statut<br /><Choix valeur={statut} vide="Tous" libelle="Filtrer par statut" options={Object.entries(STATUTS)} onChange={setStatut} /></label>
          <button type="button" style={s.btnSecondaire} onClick={exporter}>Exporter le registre {annee}</button>
        </div>
        <Etat ressource={ressource}>
          {(dons) => (
            <Tableau vide="Aucun don." colonnes={["N°", "Date", "Donateur", "Nature", "Montant (FCFA)", "Affectation", "Statut"]}
              lignes={dons.map((d) => [lienDon(d), dateFr(d.date), lienDonateur(d.donateur, d.donateur_nom), nature(d), fcfa(d.montant),
                texte(d.projet_code || d.programme_nom), <Pastille key="s" niveau={TEINTE_STATUT[d.statut]}>{STATUTS[d.statut]}</Pastille>])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function NouveauDon({ recharger }) {
  const vide = { donateur: "", date: aujourdHui(), forme: "financier", mode: "mobile_money", type_nature: "", description: "", montant: "", projet: "", programme: "", recurrent: false };
  const [form, setForm] = useState(vide);
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const donateurs = useDonnees("dons/donateurs/");
  const projets = useDonnees("projets/");
  const programmes = useDonnees("programmes/");
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  const enregistrer = (e) => {
    e.preventDefault();
    const corps = { ...form, projet: form.projet || null, programme: form.programme || null,
      ...(form.forme === "financier" ? { type_nature: "" } : { mode: "", recurrent: false }) };
    api.post("dons/dons/", corps)
      .then((res) => {
        const suite = res.data.statut === "valide" ? "validé" : "à vérifier par la Direction (montant au-dessus du seuil)";
        setMessage({ erreur: "", succes: `Don ${res.data.numero} enregistré, ${suite}.` });
        setForm(vide);
        recharger();
      })
      .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  return (
    <Carte titre="Enregistrer un don" style={{ marginBottom: "1rem" }}>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      <form onSubmit={enregistrer} style={formLigne}>
        <label>Donateur<br /><Choix valeur={form.donateur} vide="Choisir…" libelle="Donateur" options={(donateurs.data || []).map((d) => [d.id, nomComplet(d)])}
          onChange={(donateur) => setForm({ ...form, donateur })} /></label>
        <label>Date<br /><input type="date" required value={form.date} onChange={champ("date")} style={s.champ} /></label>
        <label>Forme<br /><Choix valeur={form.forme} libelle="Forme du don" options={Object.entries(FORMES)} onChange={(forme) => setForm({ ...form, forme })} /></label>
        {form.forme === "financier" ? (
          <>
            <label>Mode<br /><Choix valeur={form.mode} libelle="Mode de paiement" options={Object.entries(MODES)} onChange={(mode) => setForm({ ...form, mode })} /></label>
            <label style={{ alignSelf: "flex-end" }}><input type="checkbox" checked={form.recurrent} onChange={(e) => setForm({ ...form, recurrent: e.target.checked })} /> Don récurrent</label>
          </>
        ) : (
          <label>Type<br /><Choix valeur={form.type_nature} vide="Choisir…" libelle="Type de don en nature" options={Object.entries(TYPES_NATURE)}
            onChange={(type_nature) => setForm({ ...form, type_nature })} /></label>
        )}
        <label>{form.forme === "financier" ? "Montant" : "Valorisation"} (FCFA)<br />
          <input type="number" min="1" required value={form.montant} onChange={champ("montant")} style={{ ...s.champ, width: "130px" }} /></label>
        <label>Projet<br /><Choix valeur={form.projet} vide="Aucun" libelle="Projet affecté" options={(projets.data || []).map((p) => [p.id, p.code])}
          onChange={(projet) => setForm({ ...form, projet })} /></label>
        <label>Programme<br /><Choix valeur={form.programme} vide="Aucun" libelle="Programme affecté" options={(programmes.data || []).map((p) => [p.id, p.nom])}
          onChange={(programme) => setForm({ ...form, programme })} /></label>
        <label>Description<br /><input value={form.description} onChange={champ("description")} style={{ ...s.champ, minWidth: "220px" }} /></label>
        <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>Nouveau donateur : onglet <Link to="/dons?onglet=donateurs" style={s.lien}>Donateurs</Link>. Le justificatif se joint depuis la fiche du don.</div>
    </Carte>
  );
}

const VIDE_DONATEUR = { type: "particulier", nom: "", prenom: "", representant: "", email: "", telephone: "", adresse: "", canal: "", segment: "" };

function Donateurs() {
  const navigate = useNavigate();
  const ressource = useDonnees("dons/donateurs/");
  const [form, setForm] = useState(VIDE_DONATEUR);
  const [erreur, setErreur] = useState("");
  const personne = form.type === "particulier" || form.type === "diaspora";
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  const creer = (e) => {
    e.preventDefault();
    api.post("dons/donateurs/", form).then((res) => navigate(`/dons/donateurs/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      <Carte titre="Nouveau donateur" style={{ marginBottom: "1rem" }}>
        {erreur && <div style={s.erreur}>{erreur}</div>}
        <form onSubmit={creer} style={formLigne}>
          <label>Type<br /><Choix valeur={form.type} libelle="Type de donateur" options={Object.entries(TYPES)} onChange={(type) => setForm({ ...form, type })} /></label>
          <label>{personne ? "Nom" : "Organisation"}<br /><input required value={form.nom} onChange={champ("nom")} style={s.champ} /></label>
          {personne
            ? <label>Prénom<br /><input value={form.prenom} onChange={champ("prenom")} style={s.champ} /></label>
            : <label>Représentant<br /><input value={form.representant} onChange={champ("representant")} style={s.champ} /></label>}
          <label>Courriel<br /><input type="email" value={form.email} onChange={champ("email")} style={s.champ} /></label>
          <label>Téléphone<br /><input value={form.telephone} onChange={champ("telephone")} style={s.champ} /></label>
          <label>Adresse<br /><input value={form.adresse} onChange={champ("adresse")} style={s.champ} /></label>
          <label>Canal préféré<br /><Choix valeur={form.canal} vide="—" libelle="Canal préféré" options={Object.entries(CANAUX)} onChange={(canal) => setForm({ ...form, canal })} /></label>
          <label>Segment<br /><input value={form.segment} onChange={champ("segment")} style={s.champ} /></label>
          <button type="submit" style={s.btnPrimaire}>Créer</button>
        </form>
      </Carte>
      <Carte>
        <Etat ressource={ressource}>
          {(donateurs) => (
            <Tableau vide="Aucun donateur." colonnes={["Donateur", "Type", "Segment", "Courriel", "Téléphone", "Consentement"]}
              lignes={donateurs.map((d) => [lienDonateur(d.id, nomComplet(d)), TYPES[d.type], texte(d.segment), texte(d.email), texte(d.telephone),
                d.consentement ? `Oui${d.date_consentement ? `, le ${dateFr(d.date_consentement)}` : ""}` : "Non"])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function Controle({ estDirection }) {
  const ressource = useDonnees("dons/dons/", { statut: "a_verifier" });
  const reglage = useDonnees("dons/reglage/");
  const [erreur, setErreur] = useState("");
  const majSeuil = (valeur) => {
    setErreur("");
    api.put("dons/reglage/", { seuil_alerte: valeur }).then(reglage.recharger).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte style={{ marginBottom: "1rem" }}>
        <Etat ressource={reglage}>
          {(r) => (
            <label style={{ fontSize: "13px", color: "#71717A" }}>Seuil d'alerte (FCFA)<br />
              <Saisie key={r.seuil_alerte} valeur={r.seuil_alerte} largeur={140} afficher={fcfa} peutEcrire={estDirection} libelle="Seuil d'alerte" onSauve={majSeuil} />
            </label>
          )}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>
          À partir de ce montant, un don attend la décision de la Direction : conflits d'intérêts et provenance des fonds au regard du code d'éthique.
        </div>
      </Carte>
      <Carte titre="Dons à vérifier">
        <Etat ressource={ressource}>
          {(dons) => (
            <Tableau vide="Aucun don en attente de contrôle." colonnes={["N°", "Date", "Donateur", "Nature", "Montant (FCFA)"]}
              lignes={dons.map((d) => [lienDon(d), dateFr(d.date), lienDonateur(d.donateur, d.donateur_nom), nature(d), fcfa(d.montant)])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

function FondsAffectes() {
  const ressource = useDonnees("dons/synthese/", { annee: new Date().getFullYear() });
  return (
    <Carte titre="Dons affectés à un projet, depuis le début">
      <Etat ressource={ressource}>
        {(t) => (
          <Tableau vide="Aucun don affecté à un projet." colonnes={["Projet", "Dons financiers (FCFA)", "Encaissé (FCFA)", "Reste à encaisser (FCFA)", "Dons en nature (FCFA)"]}
            lignes={t.fonds_affectes.map((l) => [<Link key="p" to={`/projets/${l.projet}`} style={s.lien}>{l.code}</Link>, fcfa(l.financier), fcfa(l.encaisse),
              fcfa(l.financier - l.encaisse), fcfa(l.nature)])} />
        )}
      </Etat>
      <div style={{ ...s.note, marginTop: "8px" }}>L'encaissement d'un don financier se fait dans <Link to="/finances/recettes" style={s.lien}>Recettes</Link> : il génère l'écriture selon le schéma « Encaissement : don ».</div>
    </Carte>
  );
}
