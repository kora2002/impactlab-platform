import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { pct, s, telecharger, useDonnees } from "../conductor/outils";
import { btnLigne, fcfa, messageErreur } from "./outils";

// Une mesure est affichée à la fois sur toutes les années du plan : le tableau reste lisible sur 5 ans.
const VUES = [
  ["budget", "Budget"], ["financement_exterieur", "Financement extérieur"],
  ["fonds_propres", "Fonds propres"], ["cibles", "Indicateurs et cibles"],
];

// Matrice d'actions budgétisée (M07) : arbre objectif > axe > action, saisie en ligne, totaux calculés par le serveur.
export default function Mab({ planId, peutEcrire }) {
  const ressource = useDonnees(`planification/plans/${planId}/mab/`);
  const [vue, setVue] = useState("budget");
  const [erreur, setErreur] = useState("");

  // Toute modification passe par ici : on envoie, puis on recharge la matrice recalculée.
  const envoyer = (requete) => {
    setErreur("");
    requete.then(ressource.recharger).catch((err) => setErreur(messageErreur(err)));
  };
  // shortcut: saisie des libellés par les boîtes natives du navigateur ; à remplacer par un formulaire si le besoin grandit
  const ajouter = (url, corps, question) => {
    const libelle = window.prompt(question)?.trim();
    if (libelle) envoyer(api.post(url, { ...corps, libelle }));
  };
  const renommer = (url, actuel) => {
    const libelle = window.prompt("Nouveau libellé", actuel)?.trim();
    if (libelle && libelle !== actuel) envoyer(api.patch(url, { libelle }));
  };
  const supprimer = (url, nom) => {
    if (window.confirm(`Supprimer « ${nom} » et tout ce qu'il contient ?`)) envoyer(api.delete(url));
  };
  const outils = { peutEcrire, envoyer, ajouter, renommer, supprimer };

  return (
    <Etat ressource={ressource}>
      {(d) => {
        const prochain = (liste) => Math.max(0, ...liste.map((element) => element.numero)) + 1;
        const axes = d.objectifs.flatMap((objectif) => objectif.axes);
        const colonnes = d.annees.length + 5;
        return (
          <div>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "1rem", alignItems: "center" }}>
              {VUES.map(([code, libelle]) => (
                <button key={code} onClick={() => setVue(code)} aria-pressed={vue === code}
                  style={{ ...btnLigne, marginLeft: 0, padding: "6px 12px", fontSize: "12px", background: vue === code ? "#EEF5F7" : "#fff" }}>
                  {libelle}
                </button>
              ))}
              <span style={{ flex: 1 }} />
              <button style={s.btnSecondaire}
                onClick={() => telecharger(`planification/plans/${planId}/mab/export/`, `MAB_${d.plan.code}.xlsx`)}>
                Exporter en Excel
              </button>
            </div>
            {erreur && <div style={s.erreur}>{erreur}</div>}
            <Anomalies anomalies={d.anomalies} />

            <Carte>
              <div style={{ overflowX: "auto" }}>
                <table style={s.table}>
                  <thead>
                    <tr>
                      <th style={s.th}>Objectif / Axe / Action</th>
                      <th style={s.th}>{vue === "cibles" ? "Référence" : "Département · référent"}</th>
                      {d.annees.map((annee) => <th key={annee} style={styles.thNombre}>{annee}</th>)}
                      <th style={styles.thNombre}>{vue === "cibles" ? "Cible de la période" : "Cumul"}</th>
                      <th style={styles.thNombre}>{vue === "cibles" ? "" : "Besoin à mobiliser"}</th>
                      <th style={styles.thNombre}>{vue === "cibles" ? "" : "Couverture"}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.objectifs.map((objectif) => (
                      <Objectif key={objectif.id} objectif={objectif} annees={d.annees} vue={vue}
                        prochainAxe={prochain(axes)} {...outils} />
                    ))}
                    {vue !== "cibles" && (
                      <tr style={styles.ligneTotal}>
                        <td style={s.td} colSpan={2}>TOTAL DU PLAN</td>
                        <Totaux noeud={d.totaux} annees={d.annees} vue={vue} />
                      </tr>
                    )}
                    {d.objectifs.length === 0 && (
                      <tr><td style={s.centre} colSpan={colonnes}>Ce plan n'a pas encore d'objectif stratégique.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
              {peutEcrire && (
                <button style={{ ...s.btnSecondaire, marginTop: "12px" }}
                  onClick={() => ajouter("planification/objectifs/", { plan: planId, numero: prochain(d.objectifs) },
                    "Libellé du nouvel objectif stratégique")}>
                  Ajouter un objectif stratégique
                </button>
              )}
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}

function Objectif({ objectif, annees, vue, prochainAxe, ...outils }) {
  const { peutEcrire, ajouter, renommer, supprimer } = outils;
  const url = `planification/objectifs/${objectif.id}/`;
  return (
    <>
      <tr style={styles.ligneObjectif}>
        <td style={s.td} colSpan={2}>
          OS {objectif.numero} — {objectif.libelle}
          {peutEcrire && (
            <>
              <button style={btnLigne} onClick={() => ajouter("planification/axes/", { objectif: objectif.id, numero: prochainAxe }, "Libellé du nouvel axe stratégique")}>+ Axe</button>
              <button style={btnLigne} onClick={() => renommer(url, objectif.libelle)}>Renommer</button>
              <button style={btnLigne} onClick={() => supprimer(url, `OS ${objectif.numero}`)}>Supprimer</button>
            </>
          )}
        </td>
        <Totaux noeud={objectif} annees={annees} vue={vue} />
      </tr>
      {objectif.axes.map((axe) => <Axe key={axe.id} axe={axe} annees={annees} vue={vue} {...outils} />)}
    </>
  );
}

function Axe({ axe, annees, vue, ...outils }) {
  const { peutEcrire, ajouter, renommer, supprimer } = outils;
  const url = `planification/axes/${axe.id}/`;
  return (
    <>
      <tr style={styles.ligneAxe}>
        <td style={{ ...s.td, paddingLeft: "22px" }} colSpan={2}>
          Axe {axe.numero} — {axe.libelle}
          {peutEcrire && (
            <>
              <button style={btnLigne} onClick={() => ajouter("planification/actions/", { axe: axe.id }, "Libellé de la nouvelle action")}>+ Action</button>
              <button style={btnLigne} onClick={() => renommer(url, axe.libelle)}>Renommer</button>
              <button style={btnLigne} onClick={() => supprimer(url, `Axe ${axe.numero}`)}>Supprimer</button>
            </>
          )}
        </td>
        <Totaux noeud={axe} annees={annees} vue={vue} />
      </tr>
      {axe.actions.map((action) => <Action key={action.id} action={action} annees={annees} vue={vue} {...outils} />)}
    </>
  );
}

function Action({ action, annees, vue, peutEcrire, envoyer, ajouter, renommer, supprimer }) {
  const url = `planification/actions/${action.id}/`;
  const libelle = (
    <td style={{ ...s.td, paddingLeft: "44px" }} colSpan={vue === "cibles" ? annees.length + 5 : 1}>
      {action.libelle}
      {peutEcrire && (
        <>
          {vue === "cibles" && (
            <button style={btnLigne} onClick={() => ajouter("planification/indicateurs/", { action: action.id }, "Libellé du nouvel indicateur")}>+ Indicateur</button>
          )}
          <button style={btnLigne} onClick={() => renommer(url, action.libelle)}>Renommer</button>
          <button style={btnLigne} onClick={() => supprimer(url, action.libelle)}>Supprimer</button>
        </>
      )}
    </td>
  );

  if (vue === "cibles") {
    return (
      <>
        <tr>{libelle}</tr>
        {action.indicateurs.map((indicateur) => (
          <Indicateur key={indicateur.id} indicateur={indicateur} annees={annees}
            peutEcrire={peutEcrire} envoyer={envoyer} renommer={renommer} supprimer={supprimer} />
        ))}
      </>
    );
  }
  return (
    <tr>
      {libelle}
      <td style={s.td}>
        {["departement", "referent"].map((champ) => (
          <Saisie key={champ + action[champ]} type="text" valeur={action[champ]} peutEcrire={peutEcrire} largeur={130}
            libelle={`${champ === "departement" ? "Département" : "Référent"} — ${action.libelle}`}
            onSauve={(valeur) => envoyer(api.patch(url, { [champ]: valeur }))} />
        ))}
      </td>
      {annees.map((annee) => (
        <td key={annee} style={styles.tdNombre}>
          <Saisie key={action.par_annee[annee][vue]} valeur={action.par_annee[annee][vue] || ""} peutEcrire={peutEcrire}
            libelle={`${annee} — ${action.libelle}`} afficher={fcfa}
            onSauve={(valeur) => envoyer(api.post("planification/budgets/", { action: action.id, annee, [vue]: valeur || 0 }))} />
        </td>
      ))}
      <ResteTotaux noeud={action} vue={vue} />
    </tr>
  );
}

function Indicateur({ indicateur, annees, peutEcrire, envoyer, renommer, supprimer }) {
  const url = `planification/indicateurs/${indicateur.id}/`;
  return (
    <tr>
      <td style={{ ...s.td, paddingLeft: "66px", color: "#71717A" }}>
        {indicateur.libelle}{" "}
        <Saisie key={indicateur.unite} type="text" valeur={indicateur.unite} peutEcrire={peutEcrire} largeur={70}
          libelle={`Unité — ${indicateur.libelle}`} onSauve={(unite) => envoyer(api.patch(url, { unite }))} />
        {peutEcrire ? (
          <>
            <select value={indicateur.agregation} aria-label={`Agrégation — ${indicateur.libelle}`}
              onChange={(e) => envoyer(api.patch(url, { agregation: e.target.value }))}
              style={{ ...s.champ, padding: "3px 6px", fontSize: "12px", marginLeft: "4px" }}>
              <option value="cumul">Cumul des années</option>
              <option value="derniere">Dernière année</option>
            </select>
            <button style={btnLigne} onClick={() => renommer(url, indicateur.libelle)}>Renommer</button>
            <button style={btnLigne} onClick={() => supprimer(url, indicateur.libelle)}>Supprimer</button>
          </>
        ) : <span style={s.note}> · {indicateur.agregation === "cumul" ? "cumul" : "dernière année"}</span>}
      </td>
      <td style={s.td}>
        <Saisie key={String(indicateur.reference)} valeur={indicateur.reference} peutEcrire={peutEcrire} largeur={80}
          libelle={`Référence — ${indicateur.libelle}`}
          onSauve={(valeur) => envoyer(api.patch(url, { reference: valeur === "" ? null : valeur }))} />
      </td>
      {annees.map((annee) => (
        <td key={annee} style={styles.tdNombre}>
          <Saisie key={String(indicateur.cibles[annee])} valeur={indicateur.cibles[annee]} peutEcrire={peutEcrire} largeur={80}
            libelle={`Cible ${annee} — ${indicateur.libelle}`}
            onSauve={(valeur) => envoyer(api.post("planification/cibles/", { indicateur: indicateur.id, annee, valeur }))} />
          <Realise valeur={indicateur.realise[annee]} taux={indicateur.taux[annee]} niveau={indicateur.niveaux[annee]} />
        </td>
      ))}
      <td style={{ ...styles.tdNombre, fontWeight: "700" }}>
        {indicateur.cible_periode ?? "—"}
        <Realise valeur={indicateur.realise_periode} taux={indicateur.taux_periode} niveau={indicateur.niveau_periode} />
      </td>
      <td style={s.td} colSpan={2} />
    </tr>
  );
}

/** Cellules calculées d'une ligne de regroupement : une par année, puis cumul, besoin et couverture. */
function Totaux({ noeud, annees, vue }) {
  if (vue === "cibles") return <td style={s.td} colSpan={annees.length + 3} />;
  return (
    <>
      {annees.map((annee) => <td key={annee} style={styles.tdNombre}>{fcfa(noeud.par_annee[annee][vue])}</td>)}
      <ResteTotaux noeud={noeud} vue={vue} />
    </>
  );
}

function ResteTotaux({ noeud, vue }) {
  const couverture = noeud.taux_couverture;
  return (
    <>
      <td style={{ ...styles.tdNombre, fontWeight: "700" }}>{fcfa(noeud.cumul[vue])}</td>
      <td style={styles.tdNombre}>{fcfa(noeud.besoin)}</td>
      <td style={styles.tdNombre}>
        {couverture === null ? "—" : <Pastille niveau={couverture > 1 ? "rouge" : couverture >= 1 ? "vert" : ""}>{pct(couverture, 0)}</Pastille>}
      </td>
    </>
  );
}

/** Réalisé remonté des activités clôturées (M10-04) et taux de réalisation coloré (M06-07). Rien tant qu'aucune réalisation. */
function Realise({ valeur, taux, niveau }) {
  if (valeur === undefined || valeur === null) return null;
  return (
    <div style={{ ...s.note, fontWeight: "400", marginTop: "3px" }}>
      Réalisé : {valeur}{" "}
      {taux !== undefined && taux !== null && <Pastille niveau={niveau}>{pct(taux, 0)}</Pastille>}
    </div>
  );
}

/** Champ enregistré quand on le quitte, seulement si sa valeur a changé. En lecture seule : le texte. */
export function Saisie({ valeur, onSauve, libelle, peutEcrire, type = "number", largeur = 110, afficher = (v) => v }) {
  const initiale = valeur === null || valeur === undefined ? "" : String(valeur);
  if (!peutEcrire) return <span>{initiale === "" ? "—" : afficher(valeur)} </span>;
  return (
    <input type={type} defaultValue={initiale} aria-label={libelle} min={type === "number" ? 0 : undefined}
      placeholder={type === "text" ? libelle.split(" — ")[0] : undefined}
      style={{ ...s.champ, width: largeur, padding: "4px 6px", margin: "1px", textAlign: type === "number" ? "right" : "left" }}
      onBlur={(e) => { if (e.target.value !== initiale) onSauve(e.target.value); }} />
  );
}

function Anomalies({ anomalies }) {
  if (!anomalies.length) return <div style={s.succes}>Contrôles de cohérence : aucune anomalie.</div>;
  const parType = {};
  anomalies.forEach((a) => { (parType[a.type] ||= []).push(a.detail ? `${a.action} (${a.detail})` : a.action); });
  return (
    <div style={s.avertissement}>
      <strong>{anomalies.length} anomalie(s) à corriger</strong>
      {Object.entries(parType).map(([type, actions]) => (
        <div key={type}>{type} : {actions.join(", ")}</div>
      ))}
    </div>
  );
}

const styles = {
  thNombre:      { ...s.th, textAlign: "right" },
  tdNombre:      { ...s.td, textAlign: "right", whiteSpace: "nowrap" },
  ligneObjectif: { background: "#E4E4E7", fontWeight: "700" },
  ligneAxe:      { background: "#FAFAFA", fontWeight: "600" },
  ligneTotal:    { background: "#E4E4E7", fontWeight: "700" },
};
