import { Fragment, useState } from "react";
import api from "../../services/api";
import { Carte, Pastille } from "../conductor/ui";
import { dateFr, s } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne } from "../planification/outils";
import { NIVEAU_STATUT, STATUTS, aujourdHui, formLigne, pourcent } from "./outils";
import { Choix } from "./ui";

const COLONNES = ["Activité / tâche", "Responsable", "Début", "Fin prévue", "Statut", "Avancement"];

// Onglet « Activités et tâches » (M10) : saisie en ligne, clôture d'une activité avec ses réalisations d'indicateurs.
export default function Activites({ projet, personnes, peutEcrire, envoyer }) {
  const [cloture, setCloture] = useState(null); // id de l'activité dont on saisit la clôture

  // shortcut: libellés saisis par les boîtes natives du navigateur, comme dans la MAB
  const ajouter = (url, corps, question) => {
    const libelle = window.prompt(question)?.trim();
    if (libelle) envoyer(api.post(url, { ...corps, libelle }));
  };
  const outils = { personnes, peutEcrire, envoyer };

  return (
    <Carte>
      <div style={{ overflowX: "auto" }}>
        <table style={s.table}>
          <thead>
            <tr>{COLONNES.map((colonne) => <th key={colonne} style={s.th}>{colonne}</th>)}</tr>
          </thead>
          <tbody>
            {projet.activites.map((activite) => (
              <Fragment key={activite.id}>
                <Travail travail={activite} url={`projets/activites/${activite.id}/`} {...outils}
                  onTermine={() => setCloture(activite.id)}>
                  <button style={btnLigne}
                    onClick={() => ajouter("projets/taches/", { activite: activite.id }, "Libellé de la nouvelle tâche")}>
                    + Tâche
                  </button>
                  <button style={btnLigne} onClick={() => setCloture(activite.id)}>
                    {activite.statut === "termine" ? "Réalisations" : "Clôturer"}
                  </button>
                </Travail>
                {cloture === activite.id && (
                  <tr>
                    <td style={s.td} colSpan={COLONNES.length}>
                      <Cloture activite={activite} indicateurs={projet.indicateurs} envoyer={envoyer}
                        fermer={() => setCloture(null)} />
                    </td>
                  </tr>
                )}
                {activite.taches.map((tache) => (
                  <Travail key={tache.id} travail={tache} url={`projets/taches/${tache.id}/`} estTache {...outils} />
                ))}
              </Fragment>
            ))}
            {projet.activites.length === 0 && (
              <tr><td style={s.centre} colSpan={COLONNES.length}>Ce projet n'a pas encore d'activité.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {peutEcrire && (
        <button style={{ ...s.btnSecondaire, marginTop: "12px" }}
          onClick={() => ajouter("projets/activites/", { projet: projet.id }, "Libellé de la nouvelle activité")}>
          Ajouter une activité
        </button>
      )}
    </Carte>
  );
}

/** Ligne d'une activité ou d'une tâche. onTermine : ce que déclenche le statut « Terminé » (la clôture, pour une activité). */
function Travail({ travail, url, estTache, personnes, peutEcrire, envoyer, onTermine, children }) {
  const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
  const renommer = () => {
    const libelle = window.prompt("Nouveau libellé", travail.libelle)?.trim();
    if (libelle && libelle !== travail.libelle) envoyer(api.patch(url, { libelle }));
  };
  const supprimer = () => {
    if (window.confirm(`Supprimer « ${travail.libelle} »${estTache ? "" : " et ses tâches"} ?`)) envoyer(api.delete(url));
  };
  // L'avancement se saisit seulement là où il n'est pas calculé : ni terminé, ni activité découpée en tâches.
  const avancementSaisi = peutEcrire && travail.statut !== "termine" && !travail.taches?.length;
  const date = (champ, libelle) => (
    <Saisie key={String(travail[champ])} type="date" valeur={travail[champ]} afficher={dateFr} largeur={135}
      peutEcrire={peutEcrire} libelle={`${libelle} — ${travail.libelle}`} onSauve={modifier(champ)} />
  );

  return (
    <tr style={estTache ? undefined : { background: "#F3F5F7", fontWeight: "600" }}>
      <td style={{ ...s.td, paddingLeft: estTache ? "32px" : "10px", minWidth: "300px" }}>
        {travail.libelle}{" "}
        {travail.en_retard && <Pastille niveau="rouge">En retard</Pastille>}
        {peutEcrire && (
          <>
            {children}
            <button style={btnLigne} onClick={renommer}>Renommer</button>
            <button style={btnLigne} onClick={supprimer}>Supprimer</button>
          </>
        )}
      </td>
      <td style={s.td}>
        <Choix valeur={travail.responsable} options={personnes} vide="—" peutEcrire={peutEcrire}
          libelle={`Responsable — ${travail.libelle}`} onChange={modifier("responsable")} />
      </td>
      <td style={s.td}>{date("date_debut", "Début")}</td>
      <td style={s.td}>{date("date_fin", "Fin prévue")}</td>
      <td style={s.td}>
        {peutEcrire ? (
          <Choix valeur={travail.statut} options={Object.entries(STATUTS)} libelle={`Statut — ${travail.libelle}`}
            onChange={(statut) => (statut === "termine" && onTermine ? onTermine() : modifier("statut")(statut))} />
        ) : <Pastille niveau={NIVEAU_STATUT[travail.statut]}>{STATUTS[travail.statut]}</Pastille>}
      </td>
      <td style={{ ...s.td, whiteSpace: "nowrap" }}>
        {avancementSaisi ? (
          <>
            <Saisie key={travail.avancement} valeur={travail.avancement} largeur={65} peutEcrire
              libelle={`Avancement — ${travail.libelle}`} onSauve={modifier("avancement", 0)} /> %
          </>
        ) : pourcent(travail.avancement)}
      </td>
    </tr>
  );
}

/** Clôture d'une activité : sa date, et la valeur atteinte pour chaque indicateur des actions du projet (M10-04). */
function Cloture({ activite, indicateurs, envoyer, fermer }) {
  const [jour, setJour] = useState(activite.date_cloture || aujourdHui());
  const [valeurs, setValeurs] = useState(
    () => Object.fromEntries(indicateurs.map((indicateur) => [indicateur.id, activite.realisations[indicateur.id] ?? ""])));

  const valider = (e) => {
    e.preventDefault();
    envoyer(api.post(`projets/activites/${activite.id}/cloturer/`, { date_cloture: jour, realisations: valeurs }))
      .then((ok) => { if (ok) fermer(); });
  };

  return (
    <form onSubmit={valider} style={{ background: "#fff", border: "1px solid #d0d7de", borderRadius: "8px", padding: "12px" }}>
      <div style={{ fontWeight: "600", color: "#1a1a1a", marginBottom: "8px" }}>
        Clôture de « {activite.libelle} » : réalisations des indicateurs
      </div>
      {indicateurs.length === 0 && (
        <div style={{ ...s.note, marginBottom: "8px" }}>
          Aucun indicateur à renseigner : rattachez le projet à une action du plan dans l'onglet « Fiche et financement ».
        </div>
      )}
      <div style={formLigne}>
        <label>Date de clôture<br />
          <input type="date" required value={jour} onChange={(e) => setJour(e.target.value)} style={s.champ} />
        </label>
        {indicateurs.map((indicateur) => (
          <label key={indicateur.id}>{indicateur.libelle}{indicateur.unite && ` (${indicateur.unite})`}<br />
            <input type="number" min="0" step="any" value={valeurs[indicateur.id]} style={{ ...s.champ, width: "130px" }}
              onChange={(e) => setValeurs({ ...valeurs, [indicateur.id]: e.target.value })} />
          </label>
        ))}
        <button type="submit" style={s.btnPrimaire}>Valider la clôture</button>
        <button type="button" style={s.btnSecondaire} onClick={fermer}>Annuler</button>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>
        Les valeurs remontent dans la matrice d'actions budgétisée, sur l'année de la clôture. Une valeur vidée est retirée.
      </div>
    </form>
  );
}
