import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Depot, Fichier } from "../consultants/ui";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { TYPES, formulaire } from "./outils";

// Fiche d'une entité (M22) : paramètres et devise, acte de création, responsable et équipe, sous-entités et projets.
export default function Entite() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { utilisateur } = useAuth();
  const direction = utilisateur?.role === "direction";
  const ressource = useDonnees(`entites/${id}/`);
  const entites = useDonnees("entites/");
  const comptes = useDonnees("entites/comptes/"); // réservé à la Direction : les autres profils reçoivent un refus sans effet
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const maj = (corps) => envoyer(api.patch(`entites/${id}/`, corps));
  const supprimer = () => api.delete(`entites/${id}/`).then(() => navigate("/entites")).catch((err) => setErreur(messageErreur(err)));
  const optionsComptes = (comptes.data || []).map((c) => [c.id, c.entite ? `${c.nom} (${c.entite})` : c.nom]);
  // Une autre devise que le FCFA part avec son taux : l'ancien vaut pour une autre monnaie (annuler laisse l'API l'exiger)
  const changerDevise = (devise) => {
    const code = devise.trim().toUpperCase();
    const taux = code && code !== "XOF" && window.prompt(`Valeur d'un ${code} en FCFA :`);
    return maj(taux ? { devise, taux_fcfa: taux.replace(",", ".") } : { devise });
  };
  return (
    <div>
      <Link to="/entites" style={s.lien}>← Entités et représentations</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(e) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>{e.nom}</h1>
                <p style={s.sousTitre}>{e.type_libelle}{e.ville ? ` · ${e.ville}` : ""} · {e.pays}{e.parent_nom ? ` · rattachée à ${e.parent_nom}` : ""}</p>
              </div>
              {direction && <button type="button" style={s.btnSecondaire} onClick={() => window.confirm(`Supprimer l'entité ${e.nom} ? Cette action est irréversible.`) && supprimer()}>Supprimer l'entité</button>}
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
              <Carte titre="Paramètres">
                <TypeEtRattachement key={`${e.type}-${e.parent}`} e={e} direction={direction} maj={maj}
                  options={(entites.data || []).filter((x) => x.id !== e.id).map((x) => [x.id, x.nom])} />
                <Ligne libelle="Ville"><Saisie type="text" valeur={e.ville} largeur={160} libelle="Ville" peutEcrire={direction} onSauve={(ville) => maj({ ville })} /></Ligne>
                <Ligne libelle="Pays"><Saisie type="text" valeur={e.pays} largeur={160} libelle="Pays" peutEcrire={direction} onSauve={(pays) => maj({ pays })} /></Ligne>
                <Ligne libelle="Devise locale"><Saisie key={e.devise} type="text" valeur={e.devise} largeur={70} libelle="Devise locale" peutEcrire={direction} onSauve={changerDevise} /></Ligne>
                <Ligne libelle={`Valeur d'un ${e.devise} en FCFA`}>
                  <Saisie key={e.taux_fcfa} valeur={Number(e.taux_fcfa)} largeur={110} libelle="Taux de conversion vers le FCFA" peutEcrire={direction && e.devise !== "XOF"} onSauve={(taux_fcfa) => maj({ taux_fcfa })} />
                </Ligne>
                <Ligne libelle={`Plafond de caisse (${e.devise})`}>
                  <Saisie valeur={e.seuil_caisse} largeur={130} afficher={fcfa} libelle="Plafond de caisse" peutEcrire={direction} onSauve={(v) => maj({ seuil_caisse: v || 0 })} />
                  {e.devise !== "XOF" && <span style={s.note}> = {fcfa(e.seuil_caisse_fcfa)} FCFA</span>}
                </Ligne>
                <Ligne libelle={`Seuil de validation par le siège (${e.devise})`}>
                  <Saisie valeur={e.seuil_validation} largeur={130} afficher={fcfa} libelle="Seuil de validation par le siège" peutEcrire={direction} onSauve={(v) => maj({ seuil_validation: v || 0 })} />
                  {e.devise !== "XOF" && <span style={s.note}> = {fcfa(e.seuil_validation_fcfa)} FCFA</span>}
                </Ligne>
                <Ligne libelle="Caisse"><Saisie type="text" valeur={e.caisse} largeur={200} libelle="Caisse — libellé ou gestionnaire" peutEcrire={direction} onSauve={(caisse) => maj({ caisse })} /></Ligne>
                <div style={{ padding: "7px 0", fontSize: "13.5px" }}>
                  <div style={{ color: "var(--texte-doux)", marginBottom: "4px" }}>Comptes bancaires et mobile money (un par ligne)</div>
                  {direction
                    ? <textarea key={e.comptes} rows={3} defaultValue={e.comptes} aria-label="Comptes bancaires et mobile money" style={{ ...s.champ, width: "100%" }}
                        onBlur={(ev) => ev.target.value !== e.comptes && maj({ comptes: ev.target.value })} />
                    : <div style={{ whiteSpace: "pre-line" }}>{texte(e.comptes)}</div>}
                </div>
                <div style={{ ...s.note, marginTop: "6px" }}>Montant 0 : seuil non fixé. Seuils et caisse sont indicatifs : le circuit des réquisitions ne les applique pas encore.</div>
              </Carte>
              <Carte titre="Installation (statuts, art. 23)">
                <Ligne libelle="Acte de création"><Saisie type="text" valeur={e.acte_reference} largeur={200} libelle="Référence de l'acte de création" peutEcrire={direction} onSauve={(acte_reference) => maj({ acte_reference })} /></Ligne>
                <Ligne libelle="Date de l'acte">{direction
                  ? <input type="date" defaultValue={e.acte_date || ""} aria-label="Date de l'acte" style={s.champ} onBlur={(ev) => ev.target.value !== (e.acte_date || "") && maj({ acte_date: ev.target.value || null })} />
                  : dateFr(e.acte_date)}</Ligne>
                <Ligne libelle="Pièce">
                  <Fichier url={e.acte_fichier} />
                  {direction && <> <Depot libelle="Déposer la pièce de l'acte" onFichier={(f) => maj(formulaire({ acte_fichier: f }))} /></>}
                </Ligne>
                <Ligne libelle="Responsable">
                  <Choix valeur={e.responsable} vide="À nommer" libelle="Responsable de l'entité" peutEcrire={direction} options={direction ? optionsComptes : [[e.responsable, e.responsable_nom]]}
                    onChange={(responsable) => responsable && maj({ responsable })} />
                </Ligne>
                <Ligne libelle="Nommé(e) le">{dateFr(e.date_nomination)}</Ligne>
              </Carte>
            </div>
            <Equipe e={e} direction={direction} options={optionsComptes} envoyer={envoyer} />
            <Carte titre="Sous-entités" style={{ marginBottom: "1rem" }}>
              <Tableau vide="Aucune entité rattachée." colonnes={["Entité", "Type"]}
                lignes={e.enfants.map((x) => [<Link key="n" to={`/entites/${x.id}`} style={s.lien}>{x.nom}</Link>, x.type_libelle])} />
            </Carte>
            <Carte titre={`Projets portés : ${fcfa(e.budget_fcfa)} FCFA`}>
              <Tableau vide="Aucun projet rattaché : rattachez-les depuis l'onglet « Projets par entité »." colonnes={["Code", "Intitulé", "Phase", "Budget (FCFA)"]}
                lignes={e.projets.map((p) => [<Link key="c" to={`/projets/${p.id}`} style={s.lien}>{p.code}</Link>, p.intitule, p.phase_libelle, fcfa(p.budget)])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}

// Type et rattachement partent ensemble : passer du siège à une représentation (ou l'inverse) change les deux à la fois
function TypeEtRattachement({ e, direction, options, maj }) {
  const [choix, setChoix] = useState({ type: e.type, parent: e.parent ?? "" });
  const modifie = choix.type !== e.type || String(choix.parent) !== String(e.parent ?? "");
  return (
    <>
      <Ligne libelle="Type">
        <Choix valeur={choix.type} libelle="Type d'entité" options={Object.entries(TYPES)} peutEcrire={direction}
          onChange={(type) => setChoix({ type, parent: type === "siege" ? "" : choix.parent })} />
      </Ligne>
      <Ligne libelle="Rattachée à">
        <Choix valeur={choix.parent} vide="Aucune (siège)" libelle="Entité de rattachement" peutEcrire={direction} options={options}
          onChange={(parent) => setChoix({ ...choix, parent })} />
        {modifie && <> <button type="button" style={btnLigne} onClick={() => maj({ type: choix.type, parent: choix.parent || null })}>Enregistrer</button></>}
      </Ligne>
    </>
  );
}

function Equipe({ e, direction, options, envoyer }) {
  const [compte, setCompte] = useState("");
  const agir = (action, id) => envoyer(api.post(`entites/${e.id}/${action}/`, { compte: id })).then((ok) => ok && setCompte(""));
  return (
    <Carte titre={`Équipe (${e.equipe.length})`} style={{ marginBottom: "1rem" }}>
      <Tableau vide="Aucun compte affecté." colonnes={["Compte", "Rôle", "Affecté(e) le", ""]}
        lignes={e.equipe.map((m) => [m.compte === e.responsable ? `${m.nom} (responsable)` : m.nom, m.role, dateFr(m.date),
          direction && m.compte !== e.responsable ? <button key="r" type="button" style={btnLigne} onClick={() => agir("retirer", m.compte)}>Retirer</button> : ""])} />
      {direction && (
        <div style={{ ...formLigne, marginTop: "10px" }}>
          <label>Affecter un compte<br /><Choix valeur={compte} vide="Choisir…" libelle="Compte à affecter" options={options} onChange={setCompte} /></label>
          <button type="button" style={s.btnSecondaire} disabled={!compte} onClick={() => agir("affecter", compte)}>Affecter</button>
        </div>
      )}
      <div style={{ ...s.note, marginTop: "8px" }}>Un compte n'appartient qu'à une entité : l'affecter ici le retire de la précédente. Sans affectation, il relève du siège.</div>
    </Carte>
  );
}
