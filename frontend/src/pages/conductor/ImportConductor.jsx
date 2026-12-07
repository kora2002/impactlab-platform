import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat } from "./ui";
import { dateFr, s, telecharger, useDonnees } from "./outils";

// [champ, libellé, type de saisie, saisi en pourcentage]
const COLONNES_CIBLES = [
  ["date_debut", "Début", "date"], ["date_fin", "Fin", "date"], ["cible_jp", "Cible JP", "number"],
  ["cible_femmes", "Femmes (%)", "number", true], ["cible_pdh", "Cible PDH du Round", "number"],
  ["seuil_presence", "Seuil de présence (%)", "number", true],
  ["seuil_inactivite_jours", "Inactivité (jours)", "number"],
  ["cible_achevement_jp", "Achèvement JP (%)", "number", true],
  ["cible_deploiement_jl", "Déploiement JL (%)", "number", true],
];

export default function ImportConductor({ round, peutEcrire }) {
  const imports = useDonnees("conductor/imports/", { round });
  const [roundSaisi, setRoundSaisi] = useState(round || "Round 3");
  const [dateRef, setDateRef] = useState(() => new Date().toISOString().slice(0, 10));
  const [fichiers, setFichiers] = useState({});   // table → fichier choisi
  const [bilan, setBilan] = useState([]);
  const [enCours, setEnCours] = useState(false);
  const [serie, setSerie] = useState(0);          // vide les champs de fichier après un import

  const lancer = async () => {
    setEnCours(true);
    const resultats = [];
    for (const [table, fichier] of Object.entries(fichiers)) {
      const corps = new FormData();
      corps.append("fichier", fichier);
      corps.append("table", table);
      corps.append("round", roundSaisi);
      corps.append("date_ref", dateRef);
      try {
        const res = await api.post("conductor/import/", corps, { headers: { "Content-Type": "multipart/form-data" } });
        resultats.push(res.data);
      } catch (err) {
        resultats.push({ table, erreur: err.response?.data?.detail || "Import impossible." });
      }
    }
    setBilan(resultats);
    setFichiers({});
    setSerie(serie + 1);
    setEnCours(false);
    imports.recharger();
  };

  return (
    <div>
      {bilan.map((r) => (
        <div key={r.table} style={r.erreur ? s.erreur : r.avertissements.length || r.nb_rejets ? s.avertissement : s.succes}>
          <strong>{r.libelle || r.table}</strong>{" : "}
          {r.erreur || `${r.lignes} ligne(s) importée(s), ${r.nb_rejets} rejetée(s).`}
          {(r.avertissements || []).map((a) => <div key={a}>{a}</div>)}
          {(r.rejets || []).map((rejet) => <div key={rejet}>{rejet}</div>)}
        </div>
      ))}

      <Carte titre="Rapports Conductor du Round" style={{ marginBottom: "1rem" }}>
        {peutEcrire ? (
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "1rem", fontSize: "13px", color: "#71717A" }}>
            <label>Round{" "}
              <input value={roundSaisi} onChange={(e) => setRoundSaisi(e.target.value)} style={s.champ} />
            </label>
            <label>Date du relevé{" "}
              <input type="date" value={dateRef} onChange={(e) => setDateRef(e.target.value)} style={s.champ} />
            </label>
          </div>
        ) : <div style={{ ...s.note, marginBottom: "1rem" }}>L'import est réservé à la direction et au MERL.</div>}

        <Etat ressource={imports}>
          {(d) => (
            <table style={s.table}>
              <thead>
                <tr>
                  {["Rapport", "Modèle", ...(peutEcrire ? ["Fichier CSV ou Excel"] : []), "Dernier import"].map((c) => <th key={c} style={s.th}>{c}</th>)}
                </tr>
              </thead>
              <tbody>
                {d.tables.map(({ table, libelle }) => {
                  const dernier = d.journal.find((ligne) => ligne.table === table);
                  return (
                    <tr key={table}>
                      <td style={{ ...s.td, fontWeight: "600" }}>{libelle}</td>
                      <td style={s.td}>
                        <button style={s.btnSecondaire}
                          onClick={() => telecharger(`conductor/modele/${table}/`, `modele_${table}.xlsx`)}>
                          Télécharger
                        </button>
                      </td>
                      {peutEcrire && (
                        <td style={s.td}>
                          <input key={serie} type="file" accept=".csv,.xlsx" aria-label={`Fichier ${libelle}`}
                            onChange={(e) => setFichiers({ ...fichiers, [table]: e.target.files[0] })} />
                        </td>
                      )}
                      <td style={s.td}>
                        {dernier
                          ? `Relevé du ${dateFr(dernier.date_ref)} · ${dernier.nb_lignes} lignes, ${dernier.nb_rejets} rejets · ${dernier.utilisateur__username || "—"}`
                          : "Jamais importé"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </Etat>

        {peutEcrire && (
          <div style={{ marginTop: "1rem", display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
            <button onClick={lancer} style={s.btnPrimaire}
              disabled={enCours || !roundSaisi.trim() || !Object.values(fichiers).some(Boolean)}>
              {enCours ? "Import en cours…" : "Importer les fichiers choisis"}
            </button>
            <span style={s.note}>Chaque import remplace les données du Round pour le rapport concerné.</span>
          </div>
        )}
      </Carte>

      <Cibles round={round} peutEcrire={peutEcrire} />
    </div>
  );
}

function Cibles({ round, peutEcrire }) {
  const ressource = useDonnees("conductor/cibles/", { round });
  const [erreur, setErreur] = useState("");

  const envoyer = (requete) => {
    setErreur("");
    requete.then(ressource.recharger).catch(() => setErreur("Valeur refusée : vérifiez le format."));
  };
  const ajouter = (cibles) => {
    const aujourdHui = new Date().toISOString().slice(0, 10);
    envoyer(api.post("conductor/cibles/", {
      round, cohorte: Math.max(0, ...cibles.map((c) => c.cohorte)) + 1, date_debut: aujourdHui, date_fin: aujourdHui,
    }));
  };

  return (
    <Carte titre={`Cibles et seuils — ${round || "aucun Round"}`}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(cibles) => (
          <div>
            <div style={{ overflowX: "auto" }}>
              <table style={s.table}>
                <thead>
                  <tr>
                    <th style={s.th}>Cohorte</th>
                    {COLONNES_CIBLES.map(([champ, libelle]) => <th key={champ} style={s.th}>{libelle}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {cibles.map((cible) => (
                    <tr key={cible.id}>
                      <td style={{ ...s.td, fontWeight: "600" }}>{cible.cohorte}</td>
                      {COLONNES_CIBLES.map(([champ, libelle, type, pourcent]) => (
                        <td key={champ} style={s.td}>
                          <Cellule key={String(cible[champ])} valeur={cible[champ]} type={type} pourcent={pourcent}
                            libelle={`${libelle}, cohorte ${cible.cohorte}`} peutEcrire={peutEcrire}
                            onSauve={(valeur) => envoyer(api.patch(`conductor/cibles/${cible.id}/`, { [champ]: valeur }))} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div style={{ ...s.note, marginTop: "8px" }}>
              Une cible vide est « à fixer » : l'indicateur s'affiche alors sans couleur. La cible PDH du Round se saisit sur la cohorte 1.
            </div>
            {peutEcrire && round && (
              <button onClick={() => ajouter(cibles)} style={{ ...s.btnSecondaire, marginTop: "10px" }}>Ajouter une cohorte</button>
            )}
          </div>
        )}
      </Etat>
    </Carte>
  );
}

/** Cellule de cible : enregistrée quand on quitte le champ, seulement si la valeur a changé. */
function Cellule({ valeur, type, pourcent, libelle, peutEcrire, onSauve }) {
  const initiale = valeur === null ? "" : pourcent ? Math.round(valeur * 100) : valeur;
  if (!peutEcrire) {
    return initiale === "" ? "À fixer" : type === "date" ? dateFr(initiale) : pourcent ? `${initiale} %` : initiale;
  }
  return (
    <input type={type} defaultValue={initiale} aria-label={libelle}
      style={{ ...s.champ, width: type === "date" ? "140px" : "80px", padding: "5px 8px" }}
      onBlur={(e) => {
        const saisie = e.target.value;
        if (saisie === String(initiale)) return;
        onSauve(saisie === "" ? null : pourcent ? Number(saisie) / 100 : type === "number" ? Number(saisie) : saisie);
      }} />
  );
}
