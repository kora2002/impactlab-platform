import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { Cnps } from "./ui";
import { NIVEAU_LIVRABLE, NIVEAU_MISSION, ROLES_FINANCES, ROLES_SUIVI, STATUTS_INTERVENANT, STATUTS_LIVRABLE, STATUTS_MISSION, note } from "./outils";

const ONGLETS = [
  { id: "vivier", libelle: "Vivier", Contenu: Vivier },
  { id: "missions", libelle: "Missions", Contenu: Missions },
  { id: "echeances", libelle: "Échéances", Contenu: Echeances },
  { id: "honoraires", libelle: "Honoraires", Contenu: Honoraires },
];
const ROUGE = { color: "#A3261B", fontWeight: 600 };
const versIntervenant = (id, nom) => <Link key="i" to={`/consultants/intervenants/${id}`} style={s.lien}>{nom}</Link>;
const versMission = (id, intitule) => <Link key="m" to={`/consultants/missions/${id}`} style={s.lien}>{intitule}</Link>;

// Consultants et intervenants (IMPACT'LAB 360, module M16). L'onglet vit dans l'adresse.
export default function Consultants() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Consultants et intervenants</h1>
          <p style={s.sousTitre}>Vivier, missions, livrables validés par le point focal et suivi des honoraires</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des consultants" />
      </div>
      <Contenu peutSuivre={ROLES_SUIVI.includes(role)} peutPayer={ROLES_FINANCES.includes(role)} />
    </div>
  );
}

const INTERVENANT = { nom: "", statut: "consultant", expertises: "", email: "", telephone: "", tarif_presentiel: "", tarif_en_ligne: "" };

function Vivier({ peutSuivre }) {
  const navigate = useNavigate();
  const ressource = useDonnees("consultants/intervenants/");
  const [form, setForm] = useState(INTERVENANT);
  const [erreur, setErreur] = useState("");
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  const creer = (e) => {
    e.preventDefault();
    api.post("consultants/intervenants/", { ...form, tarif_presentiel: form.tarif_presentiel || null, tarif_en_ligne: form.tarif_en_ligne || null })
      .then((res) => navigate(`/consultants/intervenants/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      {peutSuivre && (
        <Carte titre="Nouvel intervenant" style={{ marginBottom: "1rem" }}>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          <form onSubmit={creer} style={formLigne}>
            <label>Nom ou cabinet<br /><input required value={form.nom} onChange={champ("nom")} style={s.champ} /></label>
            <label>Statut<br /><Choix valeur={form.statut} libelle="Statut" options={Object.entries(STATUTS_INTERVENANT)} onChange={(statut) => setForm({ ...form, statut })} /></label>
            <label>Expertises<br /><input value={form.expertises} onChange={champ("expertises")} style={{ ...s.champ, minWidth: "220px" }} /></label>
            <label>Courriel<br /><input type="email" value={form.email} onChange={champ("email")} style={s.champ} /></label>
            <label>Téléphone<br /><input value={form.telephone} onChange={champ("telephone")} style={s.champ} /></label>
            <label>Tarif jour présentiel (FCFA)<br /><input type="number" min="0" value={form.tarif_presentiel} onChange={champ("tarif_presentiel")} style={{ ...s.champ, width: "130px" }} /></label>
            <label>Tarif jour en ligne (FCFA)<br /><input type="number" min="0" value={form.tarif_en_ligne} onChange={champ("tarif_en_ligne")} style={{ ...s.champ, width: "130px" }} /></label>
            <button type="submit" style={s.btnPrimaire}>Créer</button>
          </form>
        </Carte>
      )}
      <Carte>
        <Etat ressource={ressource}>
          {(intervenants) => (
            <Tableau vide="Aucun intervenant dans le vivier." colonnes={["Intervenant", "Statut", "Expertises", "Présentiel / en ligne (FCFA)", "Note", "Missions", "Attestation CNPS"]}
              lignes={intervenants.map((i) => [versIntervenant(i.id, i.nom), i.actif ? i.statut_libelle : `${i.statut_libelle} (inactif)`, texte(i.expertises),
                `${fcfa(i.tarif_presentiel)} / ${fcfa(i.tarif_en_ligne)}`, note(i.note_moyenne), i.missions, <Cnps key="c" intervenant={i} />])} />
          )}
        </Etat>
      </Carte>
    </div>
  );
}

const MISSION = { intervenant: "", intitule: "", projet: "", activite: "", point_focal: "", debut: aujourdHui(), fin: "", honoraires: "" };

function Missions({ peutSuivre }) {
  const navigate = useNavigate();
  const [statut, setStatut] = useState("");
  const ressource = useDonnees("consultants/missions/", statut ? { statut } : undefined);
  const [form, setForm] = useState(MISSION);
  const [erreur, setErreur] = useState("");
  const creer = (e) => {
    e.preventDefault();
    const vide = (v) => v || null;
    api.post("consultants/missions/", { ...form, projet: vide(form.projet), activite: vide(form.activite), point_focal: vide(form.point_focal),
      fin: vide(form.fin), honoraires: form.honoraires || 0 })
      .then((res) => navigate(`/consultants/missions/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      {peutSuivre && <NouvelleMission form={form} setForm={setForm} erreur={erreur} creer={creer} />}
      <Carte>
        <label style={{ fontSize: "13px", color: "#71717A" }}>Statut<br />
          <Choix valeur={statut} vide="Tous" libelle="Statut des missions" options={Object.entries(STATUTS_MISSION)} onChange={setStatut} />
        </label>
        <div style={{ marginTop: "12px" }}>
          <Etat ressource={ressource}>
            {(missions) => (
              <Tableau vide="Aucune mission." colonnes={["Mission", "Intervenant", "Projet", "Point focal", "Début", "Fin", "Honoraires (FCFA)", "Statut"]}
                lignes={missions.map((m) => [versMission(m.id, m.intitule), versIntervenant(m.intervenant, m.intervenant_nom), texte(m.projet_code),
                  texte(m.point_focal_nom), dateFr(m.debut), dateFr(m.fin), fcfa(m.honoraires), <Pastille key="s" niveau={NIVEAU_MISSION[m.statut]}>{m.statut_libelle}</Pastille>])} />
            )}
          </Etat>
        </div>
      </Carte>
    </div>
  );
}

// Formulaire à part : les listes d'intervenants, de projets et de points focaux ne se chargent que pour qui peut créer
function NouvelleMission({ form, setForm, erreur, creer }) {
  const intervenants = useDonnees("consultants/intervenants/");
  const projets = useDonnees("decaissements/projets/");
  const focaux = useDonnees("consultants/points-focaux/");
  const activites = (projets.data || []).find((p) => String(p.id) === String(form.projet))?.activites || [];
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  return (
    <Carte titre="Nouvelle mission" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        <label>Intervenant<br /><Choix valeur={form.intervenant} vide="Choisir…" libelle="Intervenant"
          options={(intervenants.data || []).filter((i) => i.actif).map((i) => [i.id, i.nom])} onChange={(intervenant) => setForm({ ...form, intervenant })} /></label>
        <label>Intitulé<br /><input required value={form.intitule} onChange={champ("intitule")} style={{ ...s.champ, minWidth: "220px" }} /></label>
        <label>Projet<br /><Choix valeur={form.projet} vide="Hors projet" libelle="Projet" options={(projets.data || []).map((p) => [p.id, p.libelle])}
          onChange={(projet) => setForm({ ...form, projet, activite: "" })} /></label>
        <label>Activité<br /><Choix valeur={form.activite} vide="—" libelle="Activité" options={activites.map((a) => [a.id, a.libelle])}
          onChange={(activite) => setForm({ ...form, activite })} /></label>
        <label>Point focal<br /><Choix valeur={form.point_focal} vide="Choisir…" libelle="Point focal" options={(focaux.data || []).map((c) => [c.id, c.nom])}
          onChange={(point_focal) => setForm({ ...form, point_focal })} /></label>
        <label>Début<br /><input type="date" required value={form.debut} onChange={champ("debut")} style={s.champ} /></label>
        <label>Fin<br /><input type="date" value={form.fin} onChange={champ("fin")} style={s.champ} /></label>
        <label>Honoraires (FCFA)<br /><input type="number" min="0" value={form.honoraires} onChange={champ("honoraires")} style={{ ...s.champ, width: "130px" }} /></label>
        <button type="submit" style={s.btnPrimaire}>Créer</button>
      </form>
    </Carte>
  );
}

function Echeances() {
  const ressource = useDonnees("consultants/echeances/");
  return (
    <Carte>
      <Etat ressource={ressource}>
        {(livrables) => (
          <div>
            <p style={{ fontSize: "14px" }}><strong>{livrables.filter((l) => l.en_retard).length}</strong> livrable(s) en retard sur {livrables.length} en attente de validation.</p>
            <Tableau vide="Aucun livrable en attente." colonnes={["Échéance", "Livrable", "Mission", "Intervenant", "Montant (FCFA)", "Statut"]}
              lignes={livrables.map((l) => [l.en_retard ? <span key="e" style={ROUGE}>{dateFr(l.echeance)} · en retard</span> : dateFr(l.echeance), l.libelle,
                versMission(l.mission, l.mission_intitule), l.intervenant_nom, fcfa(l.montant),
                <Pastille key="s" niveau={NIVEAU_LIVRABLE[l.statut]}>{STATUTS_LIVRABLE[l.statut]}</Pastille>])} />
          </div>
        )}
      </Etat>
    </Carte>
  );
}

function Honoraires({ peutPayer }) {
  const ressource = useDonnees("consultants/honoraires/");
  const [erreur, setErreur] = useState("");
  const majTaux = (valeur) => api.put("consultants/reglage/", { taux_retenue: valeur }).then(ressource.recharger).catch((err) => setErreur(messageErreur(err)));
  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(h) => (
          <div>
            <Carte style={{ marginBottom: "1rem" }}>
              <label style={{ fontSize: "13px", color: "#71717A" }}>Taux de retenue à la source des prochaines validations (%)<br />
                <Saisie key={h.taux_retenue} valeur={h.taux_retenue} largeur={90} peutEcrire={peutPayer} libelle="Taux de retenue" onSauve={majTaux} />
              </label>
              <div style={{ ...s.note, marginTop: "8px" }}>Chaque livrable garde le taux en vigueur le jour de sa validation. Le paiement passe par la réquisition liée au livrable.</div>
            </Carte>
            <div style={grilleChiffres}>
              <Chiffre libelle="Honoraires engagés">{fcfa(h.totaux.honoraires)} FCFA</Chiffre>
              <Chiffre libelle="Livrables validés">{fcfa(h.totaux.valide)} FCFA</Chiffre>
              <Chiffre libelle="Retenue à la source">{fcfa(h.totaux.retenue)} FCFA</Chiffre>
              <Chiffre libelle="Net payé">{fcfa(h.totaux.paye)} FCFA</Chiffre>
              <Chiffre libelle="Reste à payer">{fcfa(h.totaux.reste)} FCFA</Chiffre>
            </div>
            <Carte titre="Par mission">
              <Tableau vide="Aucune mission en cours." colonnes={["Mission", "Intervenant", "Projet", "Honoraires", "Validé", "Retenue", "Net", "Payé", "Reste à payer"]}
                lignes={h.lignes.map((l) => [versMission(l.mission, l.intitule), versIntervenant(l.intervenant, l.intervenant_nom), texte(l.projet_code),
                  fcfa(l.honoraires), fcfa(l.valide), fcfa(l.retenue), fcfa(l.net), fcfa(l.paye), fcfa(l.reste)])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}
