import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa } from "../planification/outils";
import { DEVISES, TYPES_FINANCEMENT, etiquette, formLigne, grilleChiffres } from "./outils";
import { Chiffre, Choix } from "./ui";

const TRANCHE_VIDE = { libelle: "", condition: "", date_prevue: "", montant_prevu: "" };
const CONVENTION_VIDE = { bailleur: "", convention_ref: "", devise: "XOF", montant: "", taux_change: "", date_debut: "" };
const COLONNES_TRANCHES = ["Tranche", "Condition", "Prévue le", "Montant prévu", "Reçue le", "Montant reçu", ""];
const separateur = { borderTop: "1px solid #E4E4E7", padding: "12px 0" };

// Onglet « Fiche et financement » : champs du projet (M09-02), actions du plan (M09-01), conventions et tranches (M09-06).
export default function Fiche({ projet, personnes, peutEcrire, peutFinancer, envoyer }) {
  const url = `projets/${projet.id}/`;
  // siVide : ce qu'on envoie quand le champ est vidé (null pour un champ facultatif)
  const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
  const saisie = (champ, libelle, extra) => (
    <Saisie key={String(projet[champ])} valeur={projet[champ]} peutEcrire={peutEcrire} libelle={libelle}
      onSauve={modifier(champ, "")} {...extra} />
  );
  const finances = projet.finances;

  return (
    <div>
      <div style={s.grille(2)}>
        <Carte titre="Fiche projet">
          <Ligne libelle="Code">{saisie("code", "Code du projet", { type: "text", largeur: 230 })}</Ligne>
          <Ligne libelle="Intitulé">{saisie("intitule", "Intitulé du projet", { type: "text", largeur: 280 })}</Ligne>
          <Ligne libelle="Programme">{projet.programme_nom}</Ligne>
          <Ligne libelle="Type de financement">
            <Choix valeur={projet.type_financement} options={Object.entries(TYPES_FINANCEMENT)} peutEcrire={peutEcrire}
              libelle="Type de financement" onChange={modifier("type_financement")} />
          </Ligne>
          <Ligne libelle="Début">{saisie("date_debut", "Date de début", { type: "date", largeur: 140, afficher: dateFr })}</Ligne>
          <Ligne libelle="Fin prévue">
            {saisie("date_fin", "Date de fin prévue", { type: "date", largeur: 140, afficher: dateFr, onSauve: modifier("date_fin") })}
          </Ligne>
          <Ligne libelle="Budget (FCFA)">
            {saisie("budget", "Budget du projet", { largeur: 150, afficher: fcfa, onSauve: modifier("budget", 0) })}
          </Ligne>
          <Ligne libelle="Chef de projet">
            <Choix valeur={projet.chef_projet} options={personnes} vide="—" peutEcrire={peutEcrire}
              libelle="Chef de projet" onChange={modifier("chef_projet")} />
          </Ligne>
        </Carte>
        <ActionsDuPlan projet={projet} peutEcrire={peutEcrire} envoyer={envoyer} />
      </div>

      <div style={grilleChiffres}>
        <Chiffre libelle="Budget du projet">{fcfa(finances.budget)}</Chiffre>
        <Chiffre libelle="Financement acquis">{fcfa(finances.acquis)}</Chiffre>
        <Chiffre libelle="Reste à financer">{fcfa(finances.reste_a_financer)}</Chiffre>
        <Chiffre libelle="Reçu">{fcfa(finances.recu)}</Chiffre>
        <Chiffre libelle="Solde à recevoir">{fcfa(finances.solde_a_recevoir)}</Chiffre>
      </div>

      <Carte titre="Conventions et tranches (montants en FCFA)">
        {finances.anomalies.length > 0 && (
          <div style={s.avertissement}>
            {finances.anomalies.map((anomalie) => <div key={anomalie.type + anomalie.detail}>{anomalie.type} : {anomalie.detail}</div>)}
          </div>
        )}
        {finances.conventions.length === 0 && <div style={{ ...s.note, paddingBottom: "12px" }}>Aucune convention rattachée à ce projet.</div>}
        {finances.conventions.map((convention) => (
          <Convention key={convention.id} convention={convention} peutFinancer={peutFinancer} envoyer={envoyer} />
        ))}
        {/* la clé remonte le formulaire, donc le vide et recharge les financements libres, dès qu'une convention arrive ou part */}
        {peutFinancer && <NouvelleConvention key={finances.conventions.length} projet={projet} envoyer={envoyer} />}
      </Carte>
    </div>
  );
}

function ActionsDuPlan({ projet, peutEcrire, envoyer }) {
  const ressource = useDonnees("projets/actions-du-plan/");
  const basculer = (id) => envoyer(api.patch(`projets/${projet.id}/`, {
    actions: projet.actions.includes(id) ? projet.actions.filter((action) => action !== id) : [...projet.actions, id],
  }));

  return (
    <Carte titre="Actions du plan stratégique rattachées">
      <Etat ressource={ressource}>
        {(actions) => {
          const visibles = peutEcrire ? actions : actions.filter((action) => projet.actions.includes(action.id));
          if (!visibles.length) return <div style={s.note}>{peutEcrire ? "Le plan stratégique n'a pas encore d'action." : "Aucune action rattachée."}</div>;
          return (
            <div style={{ maxHeight: "300px", overflowY: "auto" }}>
              {visibles.map((action) => (
                <label key={action.id} style={{ display: "block", fontSize: "13px", padding: "4px 0", color: "#3F3F46" }}>
                  {peutEcrire && (
                    <input type="checkbox" checked={projet.actions.includes(action.id)} onChange={() => basculer(action.id)}
                      style={{ marginRight: "8px" }} />
                  )}
                  {action.libelle} <span style={s.note}>· {action.axe} · {action.plan}</span>
                </label>
              ))}
            </div>
          );
        }}
      </Etat>
      <div style={{ ...s.note, marginTop: "8px" }}>Les indicateurs de ces actions se renseignent à la clôture des activités.</div>
    </Carte>
  );
}

function Convention({ convention, peutFinancer, envoyer }) {
  const [form, setForm] = useState(TRANCHE_VIDE);
  const champ = (nom, requis = true) => ({
    value: form[nom], required: requis, onChange: (e) => setForm({ ...form, [nom]: e.target.value }),
  });
  const modifier = (tranche, nom, siVide) => (valeur) =>
    envoyer(api.patch(`projets/tranches/${tranche.id}/`, { [nom]: valeur === "" ? siVide : valeur }));
  const saisie = (tranche, nom, libelle, siVide, extra) => (
    <Saisie key={String(tranche[nom])} valeur={tranche[nom]} peutEcrire={peutFinancer} largeur={130}
      libelle={`${libelle} — ${tranche.libelle}`} onSauve={modifier(tranche, nom, siVide)} {...extra} />
  );

  const ajouter = (e) => {
    e.preventDefault();
    // Avec des tranches, le montant réalisé saisi à la main est remplacé par la somme des tranches reçues : on prévient.
    const ecrase = !convention.tranches.length && convention.recu > 0;
    if (ecrase && !window.confirm(
      `Cette convention porte ${fcfa(convention.recu)} FCFA de montant réalisé saisi à la main. `
      + "Dès la première tranche, il est remplacé par la somme des tranches reçues. Continuer ?")) return;
    envoyer(api.post("projets/tranches/", { ...form, financement: convention.id }))
      .then((ok) => { if (ok) setForm(TRANCHE_VIDE); });
  };

  return (
    <div style={separateur}>
      <div style={{ fontWeight: "600", fontSize: "13px", color: "#18181B", marginBottom: "6px" }}>
        {convention.bailleur}{convention.convention_ref && ` · convention ${convention.convention_ref}`} · {fcfa(convention.montant)} FCFA
        {convention.devise !== "XOF" && (
          <span style={s.note}> (≈ {fcfa(convention.montant / convention.taux_change)} {convention.devise} au taux de {convention.taux_change})</span>
        )}
        <span style={s.note}> · reçu {fcfa(convention.recu)} · solde {fcfa(convention.solde)}</span>
        {peutFinancer && (
          <button style={btnLigne} onClick={() => envoyer(api.patch(`financements/${convention.id}/`, { projet: null }))}>
            Détacher du projet
          </button>
        )}
      </div>

      {convention.tranches.length === 0
        ? <div style={s.note}>Aucune tranche : le montant reçu est celui saisi dans la page Financements.</div>
        : (
          <div style={{ overflowX: "auto" }}>
            <table style={s.table}>
              <thead>
                <tr>{COLONNES_TRANCHES.map((colonne) => <th key={colonne} style={s.th}>{colonne}</th>)}</tr>
              </thead>
              <tbody>
                {convention.tranches.map((tranche) => (
                  <tr key={tranche.id}>
                    <td style={s.td}>{tranche.libelle}</td>
                    <td style={s.td}>{tranche.condition || "—"}</td>
                    <td style={s.td}>{saisie(tranche, "date_prevue", "Date prévue", "", { type: "date", afficher: dateFr })}</td>
                    <td style={s.td}>{saisie(tranche, "montant_prevu", "Montant prévu", 0, { afficher: fcfa })}</td>
                    <td style={s.td}>{saisie(tranche, "date_reception", "Date de réception", null, { type: "date", afficher: dateFr })}</td>
                    <td style={s.td}>{saisie(tranche, "montant_recu", "Montant reçu", 0, { afficher: fcfa })}</td>
                    <td style={s.td}>
                      {peutFinancer && (
                        <button style={btnLigne} onClick={() => {
                          if (window.confirm(`Supprimer la tranche « ${tranche.libelle} » ?`)) envoyer(api.delete(`projets/tranches/${tranche.id}/`));
                        }}>Supprimer</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

      {peutFinancer && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "10px" }}>
          <label>Nouvelle tranche<br /><input {...champ("libelle")} placeholder="Avance" style={s.champ} /></label>
          <label>Condition<br /><input {...champ("condition", false)} placeholder="Rapport, audit…" style={s.champ} /></label>
          <label>Prévue le<br /><input {...champ("date_prevue")} type="date" style={s.champ} /></label>
          <label>Montant prévu (FCFA)<br /><input {...champ("montant_prevu")} type="number" min="0" style={{ ...s.champ, width: "140px" }} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter la tranche</button>
        </form>
      )}
    </div>
  );
}

// Réservé à la direction et aux finances, comme la page Financements dont il réutilise l'API.
function NouvelleConvention({ projet, envoyer }) {
  const bailleurs = useDonnees("financements/bailleurs/");
  const existants = useDonnees("financements/", { programme: projet.programme });
  const [form, setForm] = useState(CONVENTION_VIDE);
  const champ = (nom, requis = true) => ({
    value: form[nom], required: requis, onChange: (e) => setForm({ ...form, [nom]: e.target.value }),
  });
  const enDevise = form.devise !== "XOF";
  const libres = (existants.data || []).filter((financement) => !financement.projet);

  const creer = (e) => {
    e.preventDefault();
    // Montant saisi dans la devise de la convention, enregistré en FCFA au taux de la convention.
    const taux = enDevise ? Number(form.taux_change) : 1;
    envoyer(api.post("financements/", {
      projet: projet.id, bailleur: form.bailleur, convention_ref: form.convention_ref, date_debut: form.date_debut,
      devise: form.devise, taux_change: taux, montant_prevu: Math.round(form.montant * taux),
    }));
  };

  return (
    <div style={separateur}>
      <form onSubmit={creer} style={formLigne}>
        <label>Nouvelle convention : bailleur<br />
          <select {...champ("bailleur")} style={s.champ}>
            <option value="">Choisir…</option>
            {(bailleurs.data || []).map((bailleur) => <option key={bailleur.id} value={bailleur.id}>{bailleur.nom}</option>)}
          </select>
        </label>
        <label>N° de convention<br /><input {...champ("convention_ref", false)} style={s.champ} /></label>
        <label>Devise<br />
          <select {...champ("devise")} style={s.champ}>
            {DEVISES.map((devise) => <option key={devise} value={devise}>{devise === "XOF" ? "FCFA" : devise}</option>)}
          </select>
        </label>
        <label>Montant ({enDevise ? form.devise : "FCFA"})<br />
          <input {...champ("montant")} type="number" min="0" step="any" style={{ ...s.champ, width: "140px" }} />
        </label>
        {enDevise && (
          <label>Taux vers le FCFA<br />
            <input {...champ("taux_change")} type="number" min="0" step="any" placeholder="655,957" style={{ ...s.champ, width: "110px" }} />
          </label>
        )}
        <label>Début<br /><input {...champ("date_debut")} type="date" style={s.champ} /></label>
        <button type="submit" style={s.btnSecondaire}>Ajouter la convention</button>
      </form>
      {libres.length > 0 && (
        <label style={{ ...etiquette, display: "block", marginTop: "12px" }}>
          Ou rattacher un financement déjà saisi pour ce programme{" "}
          <select value="" style={s.champ}
            onChange={(e) => envoyer(api.patch(`financements/${e.target.value}/`, { projet: projet.id }))}>
            <option value="">Choisir…</option>
            {libres.map((financement) => (
              <option key={financement.id} value={financement.id}>
                {financement.bailleur_nom} — {financement.convention_ref || "sans référence"} — {fcfa(financement.montant_prevu)} FCFA
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  );
}
