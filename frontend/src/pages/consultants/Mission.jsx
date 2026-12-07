import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { Depot, Fichier } from "./ui";
import { NIVEAU_LIVRABLE, ROLES_FINANCES, ROLES_SUIVI, STATUTS_LIVRABLE, STATUTS_MISSION, STATUTS_REQUISITION_PAYABLE, formulaire } from "./outils";

const ROUGE = { color: "#A3261B", fontWeight: 600 };

// Fiche d'une mission (M16) : termes, évaluation, livrables avec remise, validation par le point focal et lien avec une réquisition.
export default function Mission() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const peutSuivre = ROLES_SUIVI.includes(role);
  const ressource = useDonnees(`consultants/missions/${id}/`);
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const maj = (corps) => envoyer(api.patch(`consultants/missions/${id}/`, corps));
  return (
    <div>
      <Link to="/consultants?onglet=missions" style={s.lien}>← Missions</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(m) => {
          const droits = { peutSuivre, peutPayer: ROLES_FINANCES.includes(role), peutValider: role === "direction" || m.point_focal === utilisateur?.id };
          return (
            <div>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{m.intitule}</h1>
                  <p style={s.sousTitre}>
                    <Link to={`/consultants/intervenants/${m.intervenant}`} style={s.lien}>{m.intervenant_nom}</Link>
                    {m.projet_code ? ` · ${[m.projet_code, m.activite_libelle].filter(Boolean).join(" · ")}` : " · hors projet"} · {m.statut_libelle}
                  </p>
                </div>
              </div>
              {!m.cnps_valide && <div style={s.avertissement}>L'attestation CNPS de l'intervenant manque ou a expiré : aucun livrable ne peut être rattaché à une réquisition.</div>}
              <div style={grilleChiffres}>
                <Chiffre libelle="Honoraires">{fcfa(m.honoraires)} FCFA</Chiffre>
                <Chiffre libelle="Prévus en livrables">{fcfa(m.prevu)} FCFA</Chiffre>
                <Chiffre libelle="Validés">{fcfa(m.totaux.valide)} FCFA</Chiffre>
                <Chiffre libelle="Retenue à la source">{fcfa(m.totaux.retenue)} FCFA</Chiffre>
                <Chiffre libelle="Net payé">{fcfa(m.totaux.paye)} FCFA</Chiffre>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
                <Carte titre="Termes de la mission">
                  {[["intitule", "Intitulé", "text"], ["debut", "Début", "date"], ["fin", "Fin", "date"], ["honoraires", "Honoraires (FCFA)", "number"]].map(([champ, libelle, type]) => (
                    <Ligne key={champ} libelle={libelle}>
                      <Saisie key={`${champ}${m[champ]}`} type={type} valeur={m[champ]} largeur={type === "text" ? 220 : 150}
                        afficher={type === "date" ? dateFr : type === "number" ? fcfa : undefined} peutEcrire={peutSuivre} libelle={libelle}
                        onSauve={(v) => maj({ [champ]: v || (type === "date" ? null : type === "number" ? 0 : "") })} />
                    </Ligne>
                  ))}
                  <Ligne libelle="Statut">
                    <Choix valeur={m.statut} libelle="Statut" peutEcrire={peutSuivre} options={Object.entries(STATUTS_MISSION)} onChange={(statut) => maj({ statut })} />
                  </Ligne>
                  <Ligne libelle="Point focal">
                    {peutSuivre ? <PointFocal valeur={m.point_focal} onChange={(v) => maj({ point_focal: v || null })} /> : texte(m.point_focal_nom)}
                  </Ligne>
                  {[["tdr", "Termes de référence"], ["contrat", "Contrat"]].map(([champ, libelle]) => (
                    <Ligne key={champ} libelle={libelle}>
                      <Fichier url={m[champ]} /> {peutSuivre && <Depot libelle={libelle} onFichier={(f) => maj(formulaire({ [champ]: f }))} />}
                    </Ligne>
                  ))}
                </Carte>
                <Carte titre="Évaluation de la mission">
                  <Ligne libelle="Note">
                    <Choix valeur={m.note} vide="Non notée" libelle="Note" peutEcrire={peutSuivre} options={[1, 2, 3, 4, 5].map((n) => [n, `${n} / 5`])}
                      onChange={(v) => maj({ note: v || null })} />
                  </Ligne>
                  <Ligne libelle="Appréciation">
                    <Saisie key={m.appreciation} type="text" valeur={m.appreciation} largeur={260} peutEcrire={peutSuivre} libelle="Appréciation" onSauve={(appreciation) => maj({ appreciation })} />
                  </Ligne>
                  <div style={{ ...s.note, marginTop: "8px" }}>La note alimente la note moyenne de l'intervenant dans le vivier.</div>
                </Carte>
              </div>
              <Livrables m={m} droits={droits} envoyer={envoyer} />
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

function PointFocal({ valeur, onChange }) {
  const focaux = useDonnees("consultants/points-focaux/");
  return <Choix valeur={valeur} vide="Aucun" libelle="Point focal" options={(focaux.data || []).map((c) => [c.id, c.nom])} onChange={onChange} />;
}

function Livrables({ m, droits, envoyer }) {
  const vide = { libelle: "", echeance: "", montant: "" };
  const [form, setForm] = useState(vide);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("consultants/livrables/", { ...form, mission: m.id, montant: form.montant || 0 })).then((ok) => ok && setForm(vide));
  };
  const action = (l, nom, corps = {}) => envoyer(api.post(`consultants/livrables/${l.id}/${nom}/`, corps));
  return (
    <Carte titre="Livrables">
      {droits.peutSuivre && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginBottom: "12px" }}>
          <label>Livrable<br /><input required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Échéance<br /><input type="date" required value={form.echeance} onChange={(e) => setForm({ ...form, echeance: e.target.value })} style={s.champ} /></label>
          <label>Part des honoraires (FCFA)<br /><input type="number" min="0" value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "130px" }} /></label>
          <button type="submit" style={s.btnPrimaire}>Ajouter</button>
        </form>
      )}
      <Tableau vide="Aucun livrable prévu." colonnes={["Échéance", "Livrable", "Montant (FCFA)", "Statut", "Fichier", "Retenue (FCFA)", "Réquisition", "Actions"]}
        lignes={m.livrables.map((l) => [
          l.en_retard ? <span key="e" style={ROUGE}>{dateFr(l.echeance)} · en retard</span> : dateFr(l.echeance),
          l.libelle, fcfa(l.montant),
          <div key="s"><Pastille niveau={NIVEAU_LIVRABLE[l.statut]}>{STATUTS_LIVRABLE[l.statut]}</Pastille>
            {l.statut === "rejete" && <div style={{ ...s.note, marginTop: "4px" }}>Motif : {l.motif}</div>}
            {l.statut === "valide" && <div style={{ ...s.note, marginTop: "4px" }}>par {l.valide_par_nom} le {dateFr(l.date_validation)}</div>}
            {l.date_remise && l.statut === "remis" && <div style={{ ...s.note, marginTop: "4px" }}>remis le {dateFr(l.date_remise)}</div>}</div>,
          <Fichier key="f" url={l.fichier} />,
          l.statut === "valide" ? fcfa(l.retenue) : "—",
          <Requisition key="r" l={l} projet={m.projet} peutPayer={droits.peutPayer && m.cnps_valide} action={action} />,
          <Actions key="a" l={l} droits={droits} action={action} envoyer={envoyer} />,
        ])} />
      <div style={{ ...s.note, marginTop: "8px" }}>
        Le point focal ou la Direction valide chaque livrable remis. Une fois validé, la Direction ou les Finances le rattachent à la réquisition qui le paie.
      </div>
    </Carte>
  );
}

function Actions({ l, droits, action, envoyer }) {
  const [motif, setMotif] = useState(null);
  const boutons = [];
  if (droits.peutSuivre && ["attendu", "rejete"].includes(l.statut)) {
    boutons.push(<label key="r" style={{ fontSize: "12px" }}>Remise<br />
      <Depot libelle={`Fichier remis pour ${l.libelle}`} onFichier={(fichier) => action(l, "remettre", formulaire({ fichier }))} />
      <button type="button" style={btnLigne} onClick={() => action(l, "remettre")}>Remis sans fichier</button></label>);
  }
  if (droits.peutValider && l.statut === "remis") {
    if (motif === null) {
      boutons.push(<button key="v" type="button" style={btnLigne} onClick={() => action(l, "valider")}>Valider</button>,
        <button key="j" type="button" style={btnLigne} onClick={() => setMotif("")}>Rejeter</button>);
    } else {
      boutons.push(<span key="m"><input value={motif} onChange={(e) => setMotif(e.target.value)} placeholder="Motif du rejet" aria-label="Motif du rejet" style={{ ...s.champ, width: "160px" }} />
        <button type="button" style={btnLigne} onClick={() => action(l, "rejeter", { motif }).then((ok) => ok && setMotif(null))}>Confirmer</button>
        <button type="button" style={btnLigne} onClick={() => setMotif(null)}>Annuler</button></span>);
    }
  }
  if (droits.peutSuivre && l.statut === "attendu") {
    boutons.push(<button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`consultants/livrables/${l.id}/`))}>Supprimer</button>);
  }
  return boutons.length ? <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", alignItems: "end" }}>{boutons}</div> : "—";
}

function Requisition({ l, projet, peutPayer, action }) {
  if (l.requisition) {
    return (
      <span>
        <Link to={`/finances/requisitions/${l.requisition}`} style={s.lien}>{l.requisition_reference}</Link> · {l.requisition_statut}
        {peutPayer && <button type="button" style={btnLigne} onClick={() => action(l, "lier", { requisition: null })}>Retirer</button>}
      </span>
    );
  }
  return l.statut === "valide" && peutPayer ? <ChoixRequisition projet={projet} onChange={(requisition) => action(l, "lier", { requisition })} /> : "—";
}

// Réquisitions du projet de la mission (toutes si la mission est hors projet), ni brouillon ni rejetée
function ChoixRequisition({ projet, onChange }) {
  const requisitions = useDonnees("decaissements/requisitions/", { statut: STATUTS_REQUISITION_PAYABLE, ...(projet ? { projet } : {}) });
  return <Choix valeur="" vide="Rattacher à…" libelle="Réquisition de paiement" onChange={(v) => v && onChange(v)}
    options={(requisitions.data || []).map((r) => [r.id, `${r.reference} · ${r.objet}`])} />;
}
