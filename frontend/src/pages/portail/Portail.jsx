import { useState } from "react";
import { Navigate, NavLink, Outlet } from "react-router-dom";
import api from "../../services/api";
import { getUtilisateur } from "../../services/authService";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, fcfa } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Avancement, Chiffre, Choix, Tableau } from "../projets/ui";
import { NIVEAU_PAIEMENT, OPERATEURS, dateHeure, useEnvoi } from "./outils";

// Portail extranet (IMPACT'LAB 360, M24-04 et M24-05) : un compte relié à une fiche (membre, bénévole, consultant,
// bailleur ou partenaire, donateur) n'y voit que ses propres données, en lecture. L'API refuse tout le reste à ce compte.

/** Réservé aux comptes du portail ; un compte interne retourne à l'accueil. */
export function PortailProtege({ children }) {
  if (!localStorage.getItem("access")) return <Navigate to="/login" replace />;
  if (!getUtilisateur()?.portail) return <Navigate to="/" replace />;
  return children;
}

const PAYANTS = ["membre", "donateur"];
const lienNav = ({ isActive }) => ({ ...s.lien, textDecoration: isActive ? "underline" : "none", color: "var(--texte)" });

export function PortailLayout() {
  const { utilisateur, deconnexion } = useAuth();
  return (
    <div style={{ minHeight: "100vh", background: "var(--fond)" }}>
      <header style={{ ...s.carte, borderRadius: 0, display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: "16px" }}>Portail Impact'Lab</div>
          <div style={s.note}>{utilisateur?.nom || utilisateur?.username}</div>
        </div>
        <nav aria-label="Portail" style={{ display: "flex", gap: "16px", alignItems: "center", fontSize: "14px" }}>
          <NavLink to="/portail" end style={lienNav}>Mon espace</NavLink>
          {PAYANTS.includes(utilisateur?.portail) && <NavLink to="/portail/paiements" style={lienNav}>Paiement en ligne</NavLink>}
          <button type="button" style={s.btnSecondaire} onClick={deconnexion}>Se déconnecter</button>
        </nav>
      </header>
      <main id="contenu" style={{ maxWidth: "1100px", margin: "0 auto", padding: "1.5rem 1rem" }}>
        <Outlet />
      </main>
    </div>
  );
}

const estDate = (v) => typeof v === "string" && /^\d{4}-\d{2}-\d{2}/.test(v);
const valeur = (v) => (estDate(v) ? dateFr(v) : texte(v));

export function EspacePortail() {
  const ressource = useDonnees("portail/espace/");
  return (
    <Etat ressource={ressource}>
      {(e) => {
        const Contenu = CONTENUS[e.espace];
        return (
          <div style={{ display: "grid", gap: "1rem" }}>
            <div>
              <h1 style={s.titre}>{e.libelle}</h1>
              <p style={s.sousTitre}>Vos informations telles qu'Impact'Lab les tient à jour. Pour une correction, écrivez à votre contact Impact'Lab.</p>
            </div>
            <Carte titre="Ma fiche">
              {Object.entries(e.fiche).map(([libelle, v]) => <Ligne key={libelle} libelle={libelle}>{valeur(v)}</Ligne>)}
            </Carte>
            <Contenu e={e} />
            <MotDePasse />
          </div>
        );
      }}
    </Etat>
  );
}

function Membre({ e }) {
  const c = e.cotisation;
  return (
    <Carte titre={`Ma cotisation ${c.annee}`}>
      <div style={grilleChiffres}>
        <Chiffre libelle="Due (FCFA)">{fcfa(c.du)}</Chiffre>
        <Chiffre libelle="Payée (FCFA)">{fcfa(c.paye)}</Chiffre>
        <Chiffre libelle="Reste à payer (FCFA)">{fcfa(c.reste)}</Chiffre>
      </div>
      <p style={{ marginBottom: "12px" }}>
        <Pastille niveau={c.a_jour ? "vert" : "orange"}>{c.a_jour ? "À jour de cotisation" : "Cotisation à régler"}</Pastille>
        {c.reste > 0 && <NavLink to="/portail/paiements" style={{ ...s.lien, marginLeft: "12px" }}>Payer en ligne →</NavLink>}
      </p>
      <Tableau vide="Aucun paiement enregistré." colonnes={["Date", "Nature", "Année", "Montant (FCFA)", "Mode", "Reçu"]}
        lignes={e.paiements.map((p) => [dateFr(p.date), p.nature, p.annee, fcfa(p.montant), p.mode, p.recu])} />
    </Carte>
  );
}

function Benevole({ e }) {
  return (
    <>
      <Carte titre="Mes affectations">
        <Tableau vide="Aucune affectation." colonnes={["Projet", "Activité", "Rôle", "Du", "Au"]}
          lignes={e.affectations.map((a) => [a.projet, texte(a.activite), texte(a.role), dateFr(a.debut), dateFr(a.fin)])} />
      </Carte>
      <Carte titre={`Mes heures de bénévolat : ${e.heures.toLocaleString("fr-FR")} h`}>
        <Tableau vide="Aucune heure enregistrée." colonnes={["Date", "Heures", "Description"]}
          lignes={e.pointages.map((p) => [dateFr(p.date), p.heures.toLocaleString("fr-FR"), texte(p.description)])} />
      </Carte>
    </>
  );
}

function Consultant({ e }) {
  if (!e.missions.length) return <Carte titre="Mes missions"><div style={s.note}>Aucune mission.</div></Carte>;
  return e.missions.map((m) => (
    <Carte key={`${m.intitule}-${m.debut}`} titre={m.intitule}>
      <Ligne libelle="Projet">{texte(m.projet)}</Ligne>
      <Ligne libelle="Période">{dateFr(m.debut)} au {dateFr(m.fin)}</Ligne>
      <Ligne libelle="Honoraires (FCFA)">{fcfa(m.honoraires)}</Ligne>
      <Ligne libelle="État">{m.statut}</Ligne>
      <div style={{ marginTop: "10px" }}>
        <Tableau vide="Aucun livrable attendu." colonnes={["Livrable", "Échéance", "État", "Remis le"]}
          lignes={m.livrables.map((l) => [l.libelle, dateFr(l.echeance), l.statut, dateFr(l.remis_le)])} />
      </div>
    </Carte>
  ));
}

function Partenaire({ e }) {
  return (
    <>
      {e.projets.map((p) => (
        <Carte key={p.code} titre={`${p.intitule} (${p.code})`}>
          <Ligne libelle="Phase">{p.phase}</Ligne>
          <Ligne libelle="Période">{dateFr(p.debut)} au {dateFr(p.fin)}</Ligne>
          <Ligne libelle="Budget (FCFA)">{fcfa(p.budget)}</Ligne>
          <Ligne libelle="Avancement moyen des activités"><Avancement valeur={p.avancement} /></Ligne>
          <div style={{ marginTop: "10px" }}>
            <Tableau vide="Aucune activité planifiée." colonnes={["Activité", "État", "Avancement", "Échéance"]}
              lignes={p.activites.map((a) => [a.libelle, a.statut, <Avancement key="a" valeur={a.avancement} />, dateFr(a.fin)])} />
          </div>
        </Carte>
      ))}
      {!e.projets.length && <Carte titre="Mes projets"><div style={s.note}>Aucun projet relié à vos conventions ou financements.</div></Carte>}
      <Carte titre="Mes conventions">
        <Tableau vide="Aucune convention." colonnes={["Référence", "Objet", "Type", "Montant (FCFA)", "Du", "Au", "État"]}
          lignes={e.conventions.map((c) => [c.reference, c.objet, c.type, fcfa(c.montant), dateFr(c.debut), dateFr(c.fin), c.statut])} />
      </Carte>
      {e.financements.length > 0 && (
        <Carte titre="Mes financements">
          <Tableau vide="" colonnes={["Projet ou programme", "Prévu (FCFA)", "Réalisé (FCFA)", "Exécution", "État"]}
            lignes={e.financements.map((f) => [f.projet, fcfa(f.prevu), fcfa(f.realise), `${Math.round(f.taux)} %`, f.statut])} />
        </Carte>
      )}
    </>
  );
}

function Donateur({ e }) {
  return (
    <Carte titre="Mes dons">
      <p style={{ marginBottom: "12px" }}><NavLink to="/portail/paiements" style={s.lien}>Faire un don en ligne →</NavLink></p>
      <Tableau vide="Aucun don enregistré." colonnes={["Numéro", "Date", "Forme", "Montant (FCFA)", "Projet soutenu", "État"]}
        lignes={e.dons.map((d) => [d.numero, dateFr(d.date), d.forme, fcfa(d.montant), texte(d.projet), d.statut])} />
    </Carte>
  );
}

const CONTENUS = { membre: Membre, benevole: Benevole, consultant: Consultant, partenaire: Partenaire, donateur: Donateur };

function MotDePasse() {
  const { deconnexion } = useAuth();
  const [form, setForm] = useState({ ancien_mdp: "", nouveau_mdp: "" });
  const [erreur, envoyer] = useEnvoi();
  // Le changement ferme la session en cours (jetons révoqués) : on se reconnecte avec le nouveau mot de passe
  const changer = (ev) => { ev.preventDefault(); envoyer(api.post("users/changer-mdp/", form)).then((ok) => ok && deconnexion()); };
  return (
    <Carte titre="Changer mon mot de passe">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form style={formLigne} onSubmit={changer}>
        <label>Mot de passe actuel<br /><input style={s.champ} type="password" autoComplete="current-password" required value={form.ancien_mdp} onChange={(e) => setForm({ ...form, ancien_mdp: e.target.value })} /></label>
        <label>Nouveau mot de passe<br /><input style={s.champ} type="password" autoComplete="new-password" required value={form.nouveau_mdp} onChange={(e) => setForm({ ...form, nouveau_mdp: e.target.value })} /></label>
        <button type="submit" style={s.btnSecondaire}>Changer</button>
      </form>
    </Carte>
  );
}

// ─── Paiement en ligne (membres et donateurs) ─────────────────────────────────

export function PaiementsPortail() {
  const espace = useDonnees("portail/espace/");
  const liste = useDonnees("portail/espace/paiements/");
  const [form, setForm] = useState({ operateur: "orange", telephone: "", montant: "", projet: "" });
  const [erreur, envoyer] = useEnvoi(liste.recharger);
  const simuler = (p, reussi) => envoyer(api.post(`portail/espace/paiements/${p.id}/simuler/`, { reussi })).then((ok) => ok && espace.recharger());
  return (
    <Etat ressource={espace}>
      {(e) => {
        if (!e.paiement) return <div style={s.note}>Le paiement en ligne est ouvert aux espaces membre et donateur.</div>;
        const montant = form.montant || (e.espace === "membre" ? String(e.cotisation.reste || "") : "");
        const payer = (ev) => {
          ev.preventDefault();
          envoyer(api.post("portail/espace/paiements/", { ...form, montant, projet: form.projet || null })).then((ok) => ok && setForm({ ...form, montant: "", projet: "" }));
        };
        return (
          <div style={{ display: "grid", gap: "1rem" }}>
            <div>
              <h1 style={s.titre}>{e.espace === "membre" ? `Payer ma cotisation ${e.cotisation.annee}` : "Faire un don"}</h1>
              <p style={s.sousTitre}>Par Mobile Money : Orange Money, MTN MoMo, Moov Money ou Wave.</p>
            </div>
            <div style={s.avertissement}>
              Démonstration : le paiement est simulé, aucun montant n'est prélevé. Le branchement à l'agrégateur de paiement reste à faire.
            </div>
            <Carte titre="Nouveau paiement">
              {erreur && <div style={s.erreur}>{erreur}</div>}
              <form style={formLigne} onSubmit={payer}>
                <label>Opérateur<br /><Choix valeur={form.operateur} libelle="Opérateur" options={Object.entries(OPERATEURS)} onChange={(operateur) => setForm({ ...form, operateur })} /></label>
                <label>Numéro Mobile Money<br /><input style={s.champ} type="tel" required value={form.telephone} onChange={(ev) => setForm({ ...form, telephone: ev.target.value })} /></label>
                <label>Montant (FCFA)<br /><input style={s.champ} type="number" min="100" step="1" required value={montant} onChange={(ev) => setForm({ ...form, montant: ev.target.value })} /></label>
                {e.espace === "donateur" && (
                  <label>Projet soutenu<br /><Choix valeur={form.projet} vide="Là où le besoin est le plus grand" libelle="Projet soutenu" options={e.projets.map((p) => [p.id, p.intitule])} onChange={(projet) => setForm({ ...form, projet })} /></label>
                )}
                <button type="submit" style={s.btnPrimaire}>Payer</button>
              </form>
            </Carte>
            <Carte titre="Mes paiements en ligne">
              <Etat ressource={liste}>
                {(paiements) => (
                  <Tableau vide="Aucun paiement en ligne." colonnes={["Référence", "Date", "Opérateur", "Montant (FCFA)", "État", "Enregistré comme", ""]}
                    lignes={paiements.map((p) => [p.reference, dateHeure(p.cree_le), OPERATEURS[p.operateur], fcfa(p.montant),
                      <Pastille key="e" niveau={NIVEAU_PAIEMENT[p.statut]}>{p.statut_libelle}</Pastille>, texte(p.suite.enregistrement),
                      p.statut === "en_attente" && (
                        <span key="s" style={{ whiteSpace: "nowrap" }}>
                          <button type="button" style={btnLigne} onClick={() => simuler(p, true)}>Simuler la confirmation</button>
                          <button type="button" style={btnLigne} onClick={() => simuler(p, false)}>Simuler un refus</button>
                        </span>
                      )])} />
                )}
              </Etat>
              <div style={{ ...s.note, marginTop: "8px" }}>
                Après le paiement, l'opérateur vous demande de valider sur votre téléphone ; ici, les boutons tiennent lieu de cette réponse.
              </div>
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}
