import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Document } from "../dons/Documents";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { Alertes } from "./Benevoles";
import { BASES, NATURES, ROLES_SUIVI, STATUTS, debutAnnee, heures, nomComplet } from "./outils";

const CHAMPS = [["email", "Courriel", "email"], ["telephone", "Téléphone", "text"], ["adresse", "Adresse", "text"], ["competences", "Compétences", "text"],
  ["disponibilites", "Disponibilités", "text"], ["date_engagement", "Engagement signé le", "date"], ["date_charte", "Charte éthique signée le", "date"], ["notes", "Notes", "text"]];

// Fiche d'un bénévole (M14) : engagement, affectations, heures, indemnités, alertes et attestation.
export default function Benevole() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const peutSuivre = ROLES_SUIVI.includes(utilisateur?.role);
  const ressource = useDonnees(`benevoles/benevoles/${id}/`);
  const [periode, setPeriode] = useState({ du: debutAnnee(), au: aujourdHui() });
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const maj = (corps) => envoyer(api.patch(`benevoles/benevoles/${id}/`, corps));
  return (
    <div>
      <Link to="/benevoles" style={s.lien}>← Bénévoles</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(b) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>{nomComplet(b)}</h1>
                <p style={s.sousTitre}>{STATUTS[b.statut]} · {heures(b.heures)} pointées depuis le début</p>
              </div>
            </div>
            {b.alertes.length > 0 && <div style={s.avertissement}>Risque de requalification : <Alertes alertes={b.alertes} /></div>}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
              <Carte titre="Fiche">
                {CHAMPS.map(([champ, libelle, type]) => (
                  <Ligne key={champ} libelle={libelle}>
                    <Saisie key={`${champ}${b[champ]}`} type={type} valeur={b[champ]} largeur={type === "date" ? 150 : 220} afficher={type === "date" ? dateFr : undefined}
                      peutEcrire={peutSuivre} libelle={libelle} onSauve={(v) => maj({ [champ]: v || (type === "date" ? null : "") })} />
                  </Ligne>
                ))}
                <Ligne libelle="Statut">
                  <Choix valeur={b.statut} libelle="Statut" peutEcrire={peutSuivre} options={Object.entries(STATUTS)} onChange={(statut) => maj({ statut })} />
                </Ligne>
              </Carte>
              <Carte titre="Attestation de bénévolat">
                <div style={formLigne}>
                  <label>Du<br /><input type="date" value={periode.du} onChange={(e) => setPeriode({ ...periode, du: e.target.value })} style={s.champ} /></label>
                  <label>Au<br /><input type="date" value={periode.au} onChange={(e) => setPeriode({ ...periode, au: e.target.value })} style={s.champ} /></label>
                </div>
                <div style={{ marginTop: "10px" }}>
                  <Link to={`/benevoles/${b.id}/attestation?du=${periode.du}&au=${periode.au}`} style={s.btnSecondaire}>Préparer l'attestation</Link>
                </div>
              </Carte>
            </div>
            <Affectations b={b} peutSuivre={peutSuivre} envoyer={envoyer} />
            <Carte titre="Heures" style={{ marginBottom: "1rem" }}>
              <Tableau vide="Aucune heure pointée." colonnes={["Date", "Projet", "Heures", "Valorisation (FCFA)", "Description"]}
                lignes={b.pointages.map((p) => [dateFr(p.date), texte(p.projet_code), heures(p.heures), fcfa(Math.round(p.heures * p.taux)), texte(p.description)])} />
              <div style={{ ...s.note, marginTop: "8px" }}>Le pointage se fait dans l'onglet <Link to="/benevoles?onglet=heures" style={s.lien}>Heures</Link>.</div>
            </Carte>
            <Carte titre="Indemnités">
              <Tableau vide="Aucune indemnité." colonnes={["Date", "Nature", "Montant (FCFA)", "Base", "Référence"]}
                lignes={b.indemnites.map((i) => [dateFr(i.date), NATURES[i.nature], fcfa(i.montant), BASES[i.base], texte(i.reference)])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}

function Affectations({ b, peutSuivre, envoyer }) {
  const projets = useDonnees("projets/");
  const vide = { projet: "", activite: "", role: "", debut: aujourdHui(), fin: "" };
  const [form, setForm] = useState(vide);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("benevoles/affectations/", { ...form, benevole: b.id, activite: form.activite || null, fin: form.fin || null }))
      .then((ok) => { if (ok) setForm(vide); });
  };
  return (
    <Carte titre="Affectations" style={{ marginBottom: "1rem" }}>
      {peutSuivre && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginBottom: "12px" }}>
          <label>Projet<br /><Choix valeur={form.projet} vide="Choisir…" libelle="Projet" options={(projets.data || []).map((p) => [p.id, p.code])}
            onChange={(projet) => setForm({ ...form, projet, activite: "" })} /></label>
          <label>Activité<br />{form.projet
            ? <ChoixActivite key={form.projet} projet={form.projet} valeur={form.activite} onChange={(activite) => setForm({ ...form, activite })} />
            : <Choix valeur="" vide="Choisir un projet" libelle="Activité" options={[]} onChange={() => {}} />}</label>
          <label>Rôle<br /><input value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} style={s.champ} /></label>
          <label>Début<br /><input type="date" required value={form.debut} onChange={(e) => setForm({ ...form, debut: e.target.value })} style={s.champ} /></label>
          <label>Fin<br /><input type="date" value={form.fin} onChange={(e) => setForm({ ...form, fin: e.target.value })} style={s.champ} /></label>
          <button type="submit" style={s.btnPrimaire}>Affecter</button>
        </form>
      )}
      <Tableau vide="Aucune affectation." colonnes={["Projet", "Activité", "Rôle", "Du", "Au", ""]}
        lignes={b.affectations.map((a) => [a.projet_code, texte(a.activite_libelle), texte(a.role), dateFr(a.debut), dateFr(a.fin),
          peutSuivre && !a.fin && <button key="f" style={btnLigne} onClick={() => envoyer(api.patch(`benevoles/affectations/${a.id}/`, { fin: aujourdHui() }))}>Terminer aujourd'hui</button>])} />
    </Carte>
  );
}

function ChoixActivite({ projet, valeur, onChange }) {
  const fiche = useDonnees(`projets/${projet}/`);
  return <Choix valeur={valeur} vide="Toutes" libelle="Activité" options={(fiche.data?.activites || []).map((a) => [a.id, a.libelle])} onChange={onChange} />;
}

export function AttestationBenevole() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const ressource = useDonnees(`benevoles/attestation/${id}/`, { du: params.get("du") || debutAnnee(), au: params.get("au") || aujourdHui() });
  return (
    <Etat ressource={ressource}>
      {(a) => (
        <Document retour={`/benevoles/${id}`} titre="Attestation de bénévolat">
          <p>Nous attestons que <strong>{nomComplet(a.benevole)}</strong> a apporté son concours bénévole à notre organisation du {dateFr(a.du)} au {dateFr(a.au)}
            {a.benevole.date_engagement ? `, dans le cadre de l'engagement bénévole signé le ${dateFr(a.benevole.date_engagement)}` : ""}.</p>
          {a.affectations.length > 0 && (
            <Tableau colonnes={["Projet", "Activité", "Rôle", "Du", "Au"]}
              lignes={a.affectations.map((x) => [x.projet_code, texte(x.activite_libelle), texte(x.role), dateFr(x.debut), x.fin ? dateFr(x.fin) : "en cours"])} />
          )}
          <p style={{ marginTop: "16px" }}>Heures de bénévolat enregistrées sur la période : <strong>{heures(a.heures)}</strong>.</p>
          <p>Nous remercions {nomComplet(a.benevole)} de son engagement.</p>
        </Document>
      )}
    </Etat>
  );
}
